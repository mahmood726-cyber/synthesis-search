// Port of allsearch/lint.py: find faults in a search strategy without running it.
import * as ovid from "./ovid.js";
import { cmpCodePoints, pyRepr, splitWS } from "./pystr.js";
import { nodeKey } from "./nodes.js";

export const UNUSED = "line is never used by the final line";

export function references(node) {
  return node ? ovid.walk(node).filter((n) => n instanceof ovid.Ref).map((n) => n.line) : [];
}

export function reachable(lines, final) {
  const table = new Map(lines.map((l) => [l.number, l]));
  const seen = new Set(), queue = [final];
  while (queue.length) {
    const number = queue.pop();
    if (!seen.has(number)) {
      seen.add(number);
      queue.push(...references(table.get(number).node));
    }
  }
  return seen;
}

/** The line numbers the final line never reaches. */
export const unused = (findings) => findings.filter((f) => f.message === UNUSED).map((f) => f.line);

export const ENDS_IN_OR = "the search ends by joining blocks with OR, so any one block is enough on its own: " +
  "if they are different ideas, use AND";

/** A warning if an AND joins what look like alternative words for one idea. */
function andOfAlternatives(node, table) {
  if (!(node instanceof ovid.Bool && node.op === "and" && node.parts.length >= 3 &&
        node.parts.every((p) => p instanceof ovid.Ref))) return "";
  const single = node.parts.filter((p) => {
    const target = table.get(p.line).node;
    return target instanceof ovid.Term || target instanceof ovid.Heading || target instanceof ovid.Adj;
  }).length;
  if (single * 3 < node.parts.length * 2) return "";
  return `joins ${node.parts.length} lines with AND, most of them single terms: ` +
    "if they are alternatives for one idea, use OR";
}

const AND_RANGE = "if they are alternatives for one idea, use or/";

/** A warning if "and/N-M" joins three or more lines. */
function andOfRange(node, text) {
  const found = /^\s*and\/([0-9]+)-([0-9]+)/i.exec(text);
  if (!(found && node instanceof ovid.Bool && node.op === "and")) return "";
  const first = Number(found[1]), last = Number(found[2]);
  if (last - first < 2) return "";
  return `joins lines ${first} to ${last} with AND, so a record must match every one: ` +
    `${AND_RANGE}${first}-${last}`;
}

/** The line that makes the final result, looking through limits and copies. */
function resultLine(table, number) {
  for (;;) {
    const node = table.get(number).node;
    if (node instanceof ovid.Ref) number = node.line;
    else if (node instanceof ovid.UnsupportedLimit) number = node.child.line;
    else if (node instanceof ovid.Bool && node.op === "and" &&
             node.parts.filter((p) => p instanceof ovid.Ref).length === 1) {
      number = node.parts.find((p) => p instanceof ovid.Ref).line;
    } else return [number, node];
  }
}

const combination = (node) => node instanceof ovid.Not ||
  (node instanceof ovid.Bool && node.parts.some((p) => p instanceof ovid.Ref));

/** The warnings about how lines are joined: shown at the top, not only in the list. */
export const joins = (findings) => findings.filter((f) =>
  f.message === ENDS_IN_OR || f.message.includes("most of them single terms") ||
  f.message.includes(AND_RANGE) ||
  f.message.endsWith(ovid.NOT_A_LINE_NUMBER));

/** Findings as {line, level ("error"|"warning"), message}. */
function bareWords(node) {
  if (node instanceof ovid.Term) return node.fields.length ? null : splitWS(node.text).length;
  if (node instanceof ovid.Bool) {
    let total = 0;
    for (const part of node.parts) {
      const n = bareWords(part);
      if (n === null) return null;
      total += n;
    }
    return total;
  }
  return null;
}

function bareSentence(node, text) {
  return node instanceof ovid.Bool && (bareWords(node) ?? 0) >= 6 && !text.includes('"') && !text.includes("(");
}

export function lint(rawLines) {
  const lines = ovid.parse(rawLines);
  const findings = [];
  const add = (number, level, message) => findings.push({ line: number, level, message });
  for (const line of lines) {
    if (line.error) { add(line.number, "error", line.error); continue; }
    for (const note of line.notes) add(line.number, "warning", note);
    const top = line.node;
    if ((top instanceof ovid.Term && !top.fields.length && splitWS(top.text).length >= 6 && !line.text.includes('"'))
        || bareSentence(top, line.text)) {
      add(line.number, "warning", "searched as separate words in all fields: is this a " +
        "search line, or a question or sentence?");
    }
    for (const node of ovid.walk(line.node)) {
      if (node instanceof ovid.Bool) {
        const counts = new Map(); // structural key: [part, times], in first-seen order
        for (const part of node.parts) {
          const k = nodeKey(part);
          if (counts.has(k)) counts.get(k)[1]++; else counts.set(k, [part, 1]);
        }
        for (const [part, times] of counts.values()) {
          if (times > 1) {
            let what;
            if (part instanceof ovid.Ref) what = `line ${part.line}`;
            else what = pyRepr("text" in part ? part.text : "name" in part ? part.name : "a part");
            add(line.number, "warning", `${what} appears ${times} times in the same ${node.op.toUpperCase()}`);
          }
        }
      }
      if (node instanceof ovid.UnsupportedLimit) add(line.number, "warning", `limit not understood: ${node.text}`);
    }
  }
  // Which lines feed the final line? Only meaningful if every line was read,
  // because the references of an unreadable line are unknown.
  if (!lines.some((l) => l.error)) {
    const used = reachable(lines, lines.length);
    for (const line of lines) if (!used.has(line.number)) add(line.number, "warning", UNUSED);
    const table = new Map(lines.map((l) => [l.number, l]));
    for (const line of lines) {
      const message = andOfAlternatives(line.node, table) || andOfRange(line.node, line.text);
      if (message) add(line.number, "warning", message);
    }
    const [number, node] = resultLine(table, lines.length);
    if (node instanceof ovid.Bool && node.op === "or" &&
        node.parts.filter((p) => p instanceof ovid.Ref && combination(table.get(p.line).node)).length >= 2) {
      add(number, "warning", ENDS_IN_OR);
    }
  }
  return findings
    .map((f, i) => [f, i])
    .sort((a, b) => (a[0].line - b[0].line) || cmpCodePoints(a[0].level, b[0].level) || (a[1] - b[1]))
    .map((p) => p[0]);
}
