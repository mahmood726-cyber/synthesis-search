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

/** Findings as {line, level ("error"|"warning"), message}. */
export function lint(rawLines) {
  const lines = ovid.parse(rawLines);
  const findings = [];
  const add = (number, level, message) => findings.push({ line: number, level, message });
  for (const line of lines) {
    if (line.error) { add(line.number, "error", line.error); continue; }
    for (const note of line.notes) add(line.number, "warning", note);
    const top = line.node;
    if (top instanceof ovid.Term && !top.fields.length && splitWS(top.text).length >= 6 && !line.text.includes('"')) {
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
  }
  return findings
    .map((f, i) => [f, i])
    .sort((a, b) => (a[0].line - b[0].line) || cmpCodePoints(a[0].level, b[0].level) || (a[1] - b[1]))
    .map((p) => p[0]);
}
