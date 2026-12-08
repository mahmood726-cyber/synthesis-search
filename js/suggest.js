// Port of allsearch/suggest.py: subject headings that missed studies carry and the strategy does
// not name. Suggestions only: nothing is added to a search.
import * as ovid from "./ovid.js";
import { cmpCodePoints } from "./pystr.js";

export const LIMIT = 8;
const GENERIC = new Set([
  "Humans", "Animals", "Male", "Female", "Adult", "Aged", "Aged, 80 and over", "Middle Aged",
  "Young Adult", "Adolescent", "Child", "Child, Preschool", "Infant", "Infant, Newborn",
  "Pregnancy", "Treatment Outcome", "Time Factors", "Follow-Up Studies", "Prospective Studies",
  "Retrospective Studies"]);

/** The Ovid line for a heading, or "" if the parser would not read it back. */
export function written(name) {
  for (const line of [`exp ${name}/`, `exp "${name}"/`]) {
    const node = ovid.parse([line])[0].node;
    if (node instanceof ovid.Heading && node.name === name) return line;
  }
  return "";
}

/** [[line, studies it stops, [[Ovid line, studies carrying it]]]] for a finished run. */
export function headings(report) {
  const named = new Set();
  for (const line of ovid.parse(report.strategy)) {
    if (!line.node) continue;
    for (const node of ovid.walk(line.node)) if (node instanceof ovid.Heading) named.add(node.name.toLowerCase());
  }
  const repaired = report.repaired_headings || {};
  for (const next of repaired instanceof Map ? repaired.values() : Object.values(repaired)) named.add(next.toLowerCase());
  const mesh = new Map(report.missed.map((s) => [s.pmid, s.mesh]));
  const stopped = new Map();
  for (const block of report.blocks) {
    if (block.wanted && block.blocks.length) {
      if (!stopped.has(block.line)) stopped.set(block.line, new Set());
      for (const pmid of block.blocks) stopped.get(block.line).add(pmid);
    }
  }
  return [...stopped].map(([number, pmids]) => {
    const counts = new Map();
    for (const pmid of pmids) {
      for (const name of new Set(mesh.get(pmid) || [])) {
        if (!GENERIC.has(name) && !named.has(name.toLowerCase())) counts.set(name, (counts.get(name) || 0) + 1);
      }
    }
    const items = [];
    for (const [name, count] of [...counts].sort((a, b) => (b[1] - a[1]) || cmpCodePoints(a[0], b[0]))) {
      const line = written(name);
      if (line) items.push([line, count]);
      if (items.length === LIMIT) break;
    }
    return [number, pmids.size, items];
  });
}
