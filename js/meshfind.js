// Find MeSH headings for a word or phrase, as Ovid's "map term to subject heading" and PubMed's MeSH
// database do, and write Ovid lines for them. The page never makes a PubMed query from this: it only adds
// Ovid text to the strategy box, which is then read and translated like any pasted line.
import { PubMedError } from "./eutils.js";

export const MAX_SHOW = 8;       // headings listed
export const MAX_WORDS = 12;     // words in a text-word line

/** The words to look up: control characters, quotes and brackets (which PubMed would read as syntax) removed. */
export function cleanQuery(text) {
  return String(text ?? "").replace(/[\u0000-\u001f"\[\]()]/g, " ").replace(/\s+/g, " ").trim();
}

const parse = (body) => {
  try { return JSON.parse(body); } catch { throw new PubMedError("PubMed MeSH reply was not readable"); }
};

/** [{heading, entry: [other names], scope, year, ui}], the best matches first. */
export async function findHeadings(client, text) {
  const q = cleanQuery(text);
  if (q.length < 2) throw new PubMedError("type at least two letters");
  if (q.length > 80) throw new PubMedError("type a shorter word or phrase");
  const found = parse(await client._call("esearch.fcgi", { db: "mesh", term: q, retmax: 20, retmode: "json" }));
  const ids = found && found.esearchresult && Array.isArray(found.esearchresult.idlist) ? found.esearchresult.idlist : null;
  if (!ids) throw new PubMedError("PubMed MeSH reply was not readable");
  if (!ids.length) return [];
  const sum = parse(await client._call("esummary.fcgi", { db: "mesh", id: ids.join(","), retmode: "json" }));
  const result = sum && sum.result, uids = result && Array.isArray(result.uids) ? result.uids : null;
  if (!uids) throw new PubMedError("PubMed MeSH reply was not readable");
  const want = q.toLowerCase();
  const out = [];
  for (const uid of uids) {
    const r = result[uid];
    if (!r || r.ds_recordtype !== "descriptor" || !Array.isArray(r.ds_meshterms) || !r.ds_meshterms.length) continue;
    const [heading, ...entry] = r.ds_meshterms.map(String);
    const names = [heading, ...entry].map((n) => n.toLowerCase());
    const rank = heading.toLowerCase() === want ? 0 : names.includes(want) ? 1 : heading.toLowerCase().startsWith(want) ? 2 : 3;
    out.push({ rank, heading, entry, scope: String(r.ds_scopenote || ""), year: String(r.ds_yearintroduced || ""), ui: String(r.ds_meshui || "") });
  }
  out.sort((a, b) => a.rank - b.rank);   // stable: PubMed's own order breaks ties
  return out.slice(0, MAX_SHOW).map(({ rank, ...rest }) => rest);
}

/** The Ovid line that searches the heading and everything under it. */
const BOOLISH = /\b(and|or|not|adj\d*)\b/i;
const quoteIf = (t) => (BOOLISH.test(t) ? `"${t}"` : t);
const NEEDS_QUOTES = /[()/]/;
export const headingLine = (heading) => {
  const h = String(heading).replace(/"/g, " ").replace(/\s+/g, " ").trim();
  return NEEDS_QUOTES.test(h) || BOOLISH.test(h) ? `exp "${h}"/` : `exp ${h}/`;
};

const PLAIN = /^[a-z0-9][a-z0-9 '\-]*$/i;

/**
 * An Ovid text-word line for the heading's own name and its entry terms (the other names MeSH lists).
 * Names with a comma or a bracket are inverted forms or qualifiers and are left out. Null if none remain.
 */
export function wordsLine(heading, entry) {
  const words = [];
  for (const w of [heading, ...entry]) {
    const t = String(w).trim().toLowerCase();
    if (t.length > 60 || !PLAIN.test(t) || words.includes(quoteIf(t))) continue;
    words.push(quoteIf(t));
    if (words.length === MAX_WORDS) break;
  }
  if (!words.length) return null;
  return words.length === 1 ? `${words[0]}.ti,ab.` : `(${words.join(" or ")}).ti,ab.`;
}
