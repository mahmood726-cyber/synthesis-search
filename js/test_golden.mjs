// Compare the JS port with what the Python did (js/golden/golden.json, from scripts/make_golden.py).
// Stages: ovid parse, pubmed translation rows, inputs. Exit code 1 on any mismatch.
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";
import * as ovid from "./ovid.js";
import { translation } from "./translation.js";
import * as inputs from "./inputs.js";

const here = dirname(fileURLToPath(import.meta.url));
// Optional argument: another file in the same format (used for extra fuzz checks).
const golden = JSON.parse(readFileSync(process.argv[2] || join(here, "golden", "golden.json"), "utf-8"));

// A parse tree as plain JSON, as make_golden.dump does.
function dump(node) {
  if (node === null || node === undefined) return null;
  if (Array.isArray(node)) return node.map(dump);
  if (typeof node === "object") {
    const out = { t: node.constructor.name };
    for (const k of Object.keys(node)) out[k] = dump(node[k]);
    return out;
  }
  return node;
}

// Deep equality on JSON-like values (key order ignored).
function eq(a, b) {
  if (a === b) return true;
  if (typeof a !== typeof b || a === null || b === null || typeof a !== "object") return false;
  if (Array.isArray(a) !== Array.isArray(b)) return false;
  if (Array.isArray(a)) return a.length === b.length && a.every((x, i) => eq(x, b[i]));
  const ka = Object.keys(a), kb = Object.keys(b);
  return ka.length === kb.length && ka.every((k) => k in b && eq(a[k], b[k]));
}

const short = (v) => { const s = JSON.stringify(v); return s.length > 400 ? s.slice(0, 400) + "..." : s; };

// First differing path between two values.
function diff(a, b, path = "") {
  if (eq(a, b)) return null;
  if (a && b && typeof a === "object" && typeof b === "object" && Array.isArray(a) === Array.isArray(b)) {
    const keys = new Set([...Object.keys(a), ...Object.keys(b)]);
    for (const k of keys) { const d = diff(a[k], b[k], `${path}/${k}`); if (d) return d; }
  }
  return `${path}: expected ${short(a)} got ${short(b)}`;
}

const stages = {};
function record(stage, ok, label, detail) {
  const s = (stages[stage] ||= { total: 0, ok: 0, bad: [] });
  s.total++;
  if (ok) s.ok++; else s.bad.push(`${label}\n      ${detail}`);
}

golden.strategies.forEach((entry, idx) => {
  const label = `strategy #${idx} ${short(entry.lines).slice(0, 160)}`;
  // Stage (a): ovid parse.
  let parsed = null, perr = null;
  try { parsed = ovid.parse(entry.lines); } catch (e) { perr = e; }
  if (entry.error !== undefined) {
    const ok = perr instanceof ovid.StrategyError && perr.message === entry.error;
    record("ovid parse", ok, label, `expected error ${short(entry.error)} got ${perr ? short(perr.message) : "no error"}`);
    return;
  }
  if (perr) { record("ovid parse", false, label, `threw ${perr.stack}`); record("pubmed translation", false, label, "parse threw"); return; }
  const got = parsed.map((l) => ({ number: l.number, error: l.error, notes: l.notes, node: dump(l.node) }));
  const d = diff(entry.parsed, got);
  record("ovid parse", d === null, label, d);
  // Stage (b): translation rows.
  let rows;
  try {
    rows = translation(entry.lines).map((r) => ({
      number: r.number, query: r.query, refused: r.refused,
      notes: r.notes.map((n) => [n.line, n.effect, n.text, n.dropped]),
    }));
  } catch (e) { record("pubmed translation", false, label, `threw ${e.stack}`); return; }
  const d2 = diff(entry.rows, rows);
  record("pubmed translation", d2 === null, label, d2);
});

golden.texts.forEach((entry, idx) => {
  const label = `text #${idx} ${short(entry.text).slice(0, 160)}`;
  let lines, err;
  try { lines = inputs.strategyLines(entry.text); } catch (e) { err = e; }
  let ok, detail = "";
  if (entry.error !== undefined) {
    ok = err instanceof Error && err.message === entry.error;
    detail = `expected error ${short(entry.error)} got ${err ? short(err.message) : short(lines)}`;
  } else {
    ok = !err && eq(entry.lines, lines);
    detail = err ? `threw ${err.message}` : diff(entry.lines, lines);
  }
  const cr = inputs.countsRemoved(entry.text), nr = inputs.notesRemoved(entry.text);
  if (cr !== entry.counts_removed) { ok = false; detail += ` counts_removed expected ${entry.counts_removed} got ${cr}`; }
  if (nr !== entry.notes_removed) { ok = false; detail += ` notes_removed expected ${entry.notes_removed} got ${nr}`; }
  record("inputs", ok, label, detail);
});

let failed = 0;
for (const [stage, s] of Object.entries(stages)) {
  console.log(`${stage}: ${s.ok}/${s.total} matched`);
  for (const b of s.bad.slice(0, 10)) console.log(`  MISMATCH ${b}`);
  failed += s.total - s.ok;
}
console.log(failed ? `FAILED: ${failed} mismatches` : "ALL MATCH");
process.exit(failed ? 1 : 0);
