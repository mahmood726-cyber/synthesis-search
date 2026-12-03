// Port of allsearch/headings.py: what the translator needs to ask NCBI's MeSH database.
import * as ovid from "./ovid.js";
import * as pubmed from "./pubmed.js";
import { cmpCodePoints, stripChars } from "./pystr.js";
import { pyStr } from "./pyfmt.js";

export const NOT_FOUND = ["phrasesnotfound", "quotedphrasesnotfound"];
export const HEADING_TAGS = ["[mh]", "[mh:noexp]", "[majr]", "[majr:noexp]"];

// Headings below a node, parent first (as headings._walk).
function headingsIn(node) {
  const out = [];
  const go = (n) => {
    if (n === null || n === undefined) return;
    if (n instanceof ovid.Heading) out.push(n);
    for (const child of n.parts || []) go(child);
    for (const name of ["keep", "drop", "child"]) if (n[name] !== undefined && n[name] !== null) go(n[name]);
  };
  go(node);
  return out;
}

/** Strategy headings that PubMed said it could not find. `warnings` is a list of [kind, value]. */
export function reported(lines, warnings) {
  const missing = new Set();
  for (const [kind, value] of warnings) {
    const text = pyStr(value);
    if (NOT_FOUND.includes(kind) && HEADING_TAGS.some((t) => text.toLowerCase().endsWith(t))) {
      const cut = text.lastIndexOf("[");
      missing.add(stripChars(cut < 0 ? text : text.slice(0, cut), '" ').split("/")[0].toLowerCase());
    }
  }
  const found = new Map();
  for (const line of lines) {
    for (const node of headingsIn(line.node)) {
      const name = pubmed.clean(node.name);
      if (missing.has(name.toLowerCase()) && !found.has(name.toLowerCase())) found.set(name.toLowerCase(), name);
    }
  }
  return [...found.values()];
}

/** Headings the translator also searches as a pharmacological action. */
export function exploded(lines) {
  const names = new Set();
  for (const line of lines) {
    for (const node of headingsIn(line.node)) {
      if (node.explode && !node.major && !node.subheadings.length) names.add(pubmed.clean(node.name));
    }
  }
  return [...names].sort(cmpCodePoints);
}

/**
 * Run the final line, with what MeSH can add to the translation.
 * Returns [compiler, query, count, ids, mesh]; mesh = {headings: Map, classes: Map}.
 */
export async function search(client, lines, retmax = 0) {
  const final = lines.length;
  let compiler = new pubmed.Compiler(lines);
  let query = compiler.query(null, final);
  // Headings PubMed does not recognise are only known after a search.
  let [count, ids] = await client.search(query, retmax);
  const mesh = { headings: new Map(), classes: new Map() };
  for (const name of reported(lines, client.warningList())) {
    const heading = await client.meshHeading(name);
    if (heading && heading.toLowerCase() !== name.toLowerCase()) mesh.headings.set(name.toLowerCase(), heading);
  }
  const searched = exploded(lines).map((n) => (mesh.headings.has(n.toLowerCase()) ? mesh.headings.get(n.toLowerCase()) : n));
  mesh.classes = await client.narrowerDrugClasses(searched);
  if (mesh.headings.size || mesh.classes.size) {
    const improved = new pubmed.Compiler(lines, mesh.headings, mesh.classes);
    const text = improved.query(null, final);
    if (text !== query) { // an excluded heading is left as written
      compiler = improved; query = text;
      [count, ids] = await client.search(query, retmax);
    }
  }
  return [compiler, query, count, ids, mesh];
}
