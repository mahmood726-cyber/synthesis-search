// Which MeSH headings do the studies you already know carry, and does your strategy use them?
// As the Yale MeSH Analyzer does for a handful of PMIDs. It reads the records' own indexing and the
// strategy's heading lines; it makes no query and claims no more than that.
import * as ovid from "./ovid.js";

/** The heading names the strategy searches as subject headings, lower case (exploded or not). */
export function strategyHeadings(lines) {
  const names = new Set();
  for (const line of ovid.parse(lines)) {
    if (line.error || !line.node) continue;
    for (const n of ovid.walk(line.node)) if (n instanceof ovid.Heading) names.add(String(n.name).trim().toLowerCase());
  }
  return names;
}

/**
 * records: {pmid: {title, year, mesh: [heading, ...]}} as the PubMed client's describe() returns.
 * Returns {total, indexed, unindexed: [pmid], rows: [{heading, count, share, inStrategy}]}; share is of the
 * records that have MeSH (recent records may not be indexed yet). Rows: most shared first.
 */
export function meshGrid(records, lines) {
  const pmids = Object.keys(records);
  const have = strategyHeadings(lines);
  const counts = new Map();
  const unindexed = [];
  for (const id of pmids) {
    const mesh = [...new Set((records[id].mesh || []).map(String))];
    if (!mesh.length) { unindexed.push(id); continue; }
    for (const h of mesh) counts.set(h, (counts.get(h) || 0) + 1);
  }
  const indexed = pmids.length - unindexed.length;
  const rows = [...counts].map(([heading, count]) => ({ heading, count, share: indexed ? count / indexed : 0, inStrategy: have.has(heading.toLowerCase()) }))
    .sort((a, b) => b.count - a.count || (a.heading < b.heading ? -1 : a.heading > b.heading ? 1 : 0));
  return { total: pmids.length, indexed, unindexed, rows };
}
