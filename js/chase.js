// Citation chasing for the studies you already know (as Citationchaser, Google Scholar's "cited by" and Ovid's
// linked records do): which records cite them or are cited by them, and which of those does the strategy NOT
// retrieve? Those are leads to read, not misses: most will not be eligible. Links come from PubMed's own
// citation data, which covers references that publishers and PubMed Central deposited, so it is thin for
// older papers and for references to non-PubMed items.
import { PubMedError } from "./eutils.js";

export const LINKS = { citedin: "pubmed_pubmed_citedin", refs: "pubmed_pubmed_refs" };
export const MAX_KNOWN = 100;     // known studies per look
export const MAX_CHECKED = 600;   // linked records tested against the strategy
export const SHOW = 15;           // records listed

/** PMIDs linked to the known studies by one kind of link, known studies themselves left out. */
export async function linked(client, known, kind) {
  const name = LINKS[kind];
  if (!name) throw new PubMedError("unknown kind of link");
  const body = await client._call("elink.fcgi", { dbfrom: "pubmed", linkname: name, cmd: "neighbor", id: known.join(","), retmode: "json" });
  let data;
  try { data = JSON.parse(body); } catch { throw new PubMedError("PubMed link reply was not readable"); }
  if (!data || !Array.isArray(data.linksets)) throw new PubMedError("PubMed link reply was not readable");
  const skip = new Set(known.map(String));
  const out = new Set();
  for (const set of data.linksets) {
    for (const db of (set && set.linksetdbs) || []) {
      if (db.linkname !== name) continue;
      for (const id of db.links || []) { const s = String(id); if (/^\d{1,9}$/.test(s) && !skip.has(s)) out.add(s); }
    }
  }
  return [...out];
}

/**
 * known: PMIDs; query: the strategy's final PubMed query (null when it cannot be searched).
 * Returns {known, citing, cited, linked, checked, capped, retrieved, outside: [{pmid, title, year}], outsideCount}.
 */
export async function chase(client, known, query, { max = MAX_CHECKED, show = SHOW } = {}) {
  if (!known.length) throw new PubMedError("give the PubMed IDs of studies you know first");
  if (known.length > MAX_KNOWN) throw new PubMedError(`up to ${MAX_KNOWN} known studies at a time (this has ${known.length})`);
  if (!query) throw new PubMedError("the strategy cannot be searched yet, so there is nothing to compare the linked records with");
  const citing = await linked(client, known, "citedin");
  const cited = await linked(client, known, "refs");
  const all = [...new Set([...citing, ...cited])];
  const capped = all.length > max;
  const checked = all.slice(0, max);
  const got = checked.length ? await client.matching(query, checked) : new Set();
  const outsideIds = checked.filter((id) => !got.has(id));
  const list = outsideIds.slice(0, show);
  const info = list.length ? await client.describe(list) : {};
  return {
    known: known.length, citing: citing.length, cited: cited.length, linked: all.length, checked: checked.length, capped,
    retrieved: got.size, outsideCount: outsideIds.length,
    outside: list.map((id) => ({ pmid: id, title: (info[id] && info[id].title) || "", year: (info[id] && info[id].year) || "" })),
  };
}
