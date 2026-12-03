// Port of allsearch/xray.py: what a strategy catches, why it misses, and what each part costs.
import { VERSION } from "./generated.js";
import * as eutils from "./eutils.js";
import * as headings from "./headings.js";
import * as lint from "./lint.js";
import * as ovid from "./ovid.js";
import * as pubmed from "./pubmed.js";
import * as stats from "./stats.js";
import { nodeKey, sameNode } from "./nodes.js";
import { stampMinutes } from "./clock.js";
import { ValueError } from "./errors.js";
import { cmpCodePoints, cpLen, isDecimal, pyInt, pyStrip } from "./pystr.js";
import { pyStr } from "./pyfmt.js";

export const LIST_LIMIT = 10_000; // most PMIDs one PubMed search will return
export const SPARE = 10; // requests kept back from line counting

const byInt = (a, b) => { const x = pyInt(a), y = pyInt(b); return x < y ? -1 : x > y ? 1 : 0; };
const sortedInt = (items) => [...items].sort(byInt);

/**
 * Split the final line into the conditions a record must satisfy.
 * Returns [[lineNumber, node, wanted]]; wanted=false marks an exclusion.
 */
export function factors(lines, final) {
  const table = new Map(lines.map((l) => [l.number, l]));
  const found = new Map();
  const add = (number, node, wanted) => {
    const k = `${number}|${wanted}|${nodeKey(node)}`;
    if (!found.has(k)) found.set(k, [number, node, wanted]);
  };
  const walk = (node, number) => {
    if (node instanceof ovid.Ref) {
      const target = table.get(node.line);
      if (target.error) throw new pubmed.Untranslatable(`line ${node.line}: ${target.error}`);
      walk(target.node, node.line);
    } else if (node instanceof ovid.Bool && node.op === "and") {
      for (const part of node.parts) walk(part, number);
    } else if (node instanceof ovid.Not) {
      walk(node.keep, number);
      let drop = node.drop, at = number;
      if (drop instanceof ovid.Ref) { at = drop.line; drop = table.get(drop.line).node; }
      add(at, drop, false);
    } else if (node instanceof ovid.UnsupportedLimit) {
      walk(node.child, number);
    } else {
      add(number, node, true);
    }
  };
  walk(new ovid.Ref(final), final);
  return [...found.values()];
}

/** [start, end] that every record of the final line must fall in, or null. */
export function dateLimit(lines) {
  const ranges = factors(lines, lines.length).filter(([, node, wanted]) => wanted && node instanceof ovid.Dates)
    .map(([, node]) => [node.start, node.end]);
  if (!ranges.length) return null;
  const maxOf = (xs) => xs.reduce((a, b) => (cmpCodePoints(b, a) > 0 ? b : a));
  const minOf = (xs) => xs.reduce((a, b) => (cmpCodePoints(b, a) < 0 ? b : a));
  return [maxOf(ranges.map((r) => r[0])), minOf(ranges.map((r) => r[1]))];
}

/** The final query with one OR operand of one line removed. */
function without(rawLines, number, index, mesh) {
  const lines = ovid.parse(rawLines);
  const target = lines[number - 1];
  const parts = [...target.node.parts.slice(0, index), ...target.node.parts.slice(index + 1)];
  target.node = parts.length === 1 ? parts[0] : new ovid.Bool("or", parts);
  return new pubmed.Compiler(lines, mesh.headings, mesh.classes).query(null, lines.length);
}

function label(rawLines, node, number) {
  if (node instanceof ovid.Ref) return [node.line, pyStrip(rawLines[node.line - 1])];
  if (node instanceof ovid.Term) return [number, node.text];
  if (node instanceof ovid.Heading) return [number, `${node.explode ? "exp " : ""}${node.name}/`];
  return [number, "(grouped terms)"];
}

/** Terms PubMed says it could not find, leaving out spellings we generated. */
export function unrecognised(warnings, variants) {
  const out = new Map();
  for (const [kind, value] of warnings) {
    if (kind !== "phrasesnotfound" && kind !== "quotedphrasesnotfound") continue;
    const text = pyStr(value);
    const low = text.toLowerCase();
    if (low.endsWith("[pa]") || low.endsWith("[pharmacological action]")) continue; // we add [pa] ourselves
    const bare = text.split("[")[0].replace(/^[" ]+|[" ]+$/g, "").toLowerCase();
    if (!variants.has(bare) && cpLen(bare) > 1) out.set(text, null);
  }
  return [...out.keys()];
}

function pmidList(values) {
  const out = [...new Set(Array.from(values, (v) => pyStrip(String(v))).filter((v) => v))];
  if (out.some((v) => !isDecimal(v))) throw new ValueError("known studies must be given as PMIDs (digits only)");
  return out;
}

function recall(found, total) {
  const interval = stats.exactInterval(found, total);
  return { recall: total ? found / total : null, interval: interval ? [...interval] : null };
}

/**
 * Run a strategy on PubMed against PMIDs known to be relevant. held_out studies are a test:
 * only their counts are reported unless reveal is set. `client` is required (async client).
 */
export async function xray(rawLines, seeds, client, { detail = false, title = "Search strategy",
  heldOut = [], reveal = false, lineCounts = false } = {}) {
  seeds = pmidList(seeds); heldOut = pmidList(heldOut);
  if (seeds.some((s) => heldOut.includes(s))) throw new ValueError("a study cannot be both a tuning study and a held-back study");
  const lines = ovid.parse(rawLines);
  const final = lines.length;
  new pubmed.Compiler(lines).query(null, final); // fail before any request if untranslatable
  const report = {
    title, source: "PubMed", run_at: stampMinutes(), strategy: [...rawLines],
    lint: lint.lint(rawLines), status: "complete", incomplete_reason: "",
  };
  let database = { build: "", last_update: "" };
  try {
    database = await client.info();
  } catch (error) {
    if (error instanceof eutils.BudgetExhausted) throw error;
    if (!(error instanceof eutils.PubMedError)) throw error;
    report.database_note = error.message;
  }
  const [compiler, query, records, ids, mesh] = await headings.search(client, lines, LIST_LIMIT);
  report.records = records;
  report.query = query; report.repaired_headings = mesh.headings;
  report.notes = compiler.noteList().map((n) => ({ line: n.line, effect: n.effect, text: n.text, dropped: n.dropped }));
  const saved = ids.length === report.records ? ids : null;
  report.receipt = {
    tool_version: VERSION, database,
    strategy_sha256: stats.digest(rawLines.map((t, n) => `${n + 1} ${t}`)),
    query_sha256: stats.digest([query]),
    known_sha256: stats.digest(seeds),
    held_out_sha256: heldOut.length ? stats.digest(heldOut) : null,
    result_ids: saved,
    result_sha256: saved !== null ? stats.digest(saved) : null,
    line_counts: [],
  };
  const known = await client.matching(null, seeds);
  const found = await client.matching(query, sortedInt(known));
  const missed = sortedInt([...known].filter((p) => !found.has(p)));
  report.known = {
    given: seeds.length, in_pubmed: known.size,
    not_in_pubmed: sortedInt(seeds.filter((p) => !known.has(p))),
    found: sortedInt(found),
    ...recall(found.size, known.size),
  };
  report.held_out = null;
  if (heldOut.length) {
    const present = await client.matching(null, heldOut);
    const hit = await client.matching(query, sortedInt(present));
    report.held_out = {
      given: heldOut.length, in_pubmed: present.size, found: hit.size,
      ...recall(hit.size, present.size), revealed: Boolean(reveal),
      missed: reveal ? sortedInt([...present].filter((p) => !hit.has(p))) : null,
    };
  }
  const blocks = [];
  for (const [number, node, wanted] of factors(lines, final)) {
    blocks.push({ line: number, text: pyStrip(rawLines[number - 1]), wanted, blocks: [], operands: [], _node: node });
  }
  report.missed = [];
  try {
    const details = await client.describe(missed);
    report.missed = missed.map((p) => ({ pmid: p, blocked_by: [], ...(Object.prototype.hasOwnProperty.call(details, p)
      ? details[p] : { title: "", year: "", mesh: [] }) }));
    if (missed.length) {
      for (const block of blocks) {
        const part = compiler.compile(block._node, block.wanted, block.line);
        if (part === pubmed.ALL || part === pubmed.NONE) continue;
        const hit = await client.matching(part, missed);
        block.blocks = sortedInt(block.wanted ? missed.filter((p) => !hit.has(p)) : [...hit]);
        for (const study of report.missed) if (block.blocks.includes(study.pmid)) study.blocked_by.push(block.line);
      }
    }
    if (detail) {
      for (const block of blocks) {
        const node = block._node;
        if (!(block.wanted && node instanceof ovid.Bool && node.op === "or" && sameNode(lines[block.line - 1].node, node))) continue;
        for (let index = 0; index < node.parts.length; index++) {
          const [number, text] = label(rawLines, node.parts[index], block.line);
          const narrower = without(rawLines, block.line, index, mesh);
          const count = (await client.search(narrower))[0];
          const kept = await client.matching(narrower, sortedInt(found));
          block.operands.push({
            line: number, text, records_only: report.records - count,
            known_only: sortedInt([...found].filter((p) => !kept.has(p))),
          });
        }
      }
    }
    if (lineCounts) {
      for (const line of lines) {
        const entry = { line: line.number, records: null, note: "" };
        if (client.budget - client.used <= SPARE) {
          // Keep enough requests to finish the rest of the page.
          entry.note = "not counted: the request limit is nearly reached";
        } else {
          try {
            entry.records = (await client.search(new pubmed.Compiler(lines, mesh.headings, mesh.classes).query(null, line.number)))[0];
          } catch (error) {
            if (!(error instanceof pubmed.Untranslatable)) throw error;
            entry.note = error.message;
          }
        }
        report.receipt.line_counts.push(entry);
      }
    }
  } catch (error) {
    if (!(error instanceof eutils.BudgetExhausted)) throw error;
    report.status = "partial"; report.incomplete_reason = error.message;
  }
  for (const block of blocks) delete block._node;
  report.blocks = blocks;
  report.unrecognised = unrecognised(client.warningList(), compiler.variants);
  report.pubmed_warnings = client.warningList().map(([kind, value]) => ({ kind, value }));
  report.requests = client.used;
  return report;
}
