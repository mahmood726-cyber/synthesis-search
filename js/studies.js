// Port of allsearch/studies.py: put PubMed records and registry trials together, one entry per
// trial. A paper is linked to a trial only on a recorded identifier: the registry entry lists the
// PubMed ID (as a results paper or as one it linked automatically), or the PubMed record carries
// the trial number as a secondary source ID. Nothing is matched on titles or text.
import * as eutils from "./eutils.js";
import { intFromString } from "./pynum.js";
import { cmpCodePoints } from "./pystr.js";

export const EVIDENCE = { RESULT: "registry names it as a results paper",
                          DERIVED: "registry links it automatically" };
export const CARRIED = "PubMed record carries the trial number";
export const BATCH = 100; // trial numbers per PubMed request
export const NAMED_LIMIT = 400; // papers in the search read for trial numbers the registry search missed
export const ID_LIMIT = 10_000;

/** sorted(items, key=int): the keys are worked out first, so a bad one fails before anything is sorted. */
function sortedByInt(items) {
  const keyed = items.map((p) => [intFromString(p), p]);
  return keyed.sort((a, b) => (a[0] < b[0] ? -1 : a[0] > b[0] ? 1 : 0)).map((k) => k[1]);
}
const entries = (record) => new Map(Object.entries(record));

/** Group trials by whether the PubMed query retrieves a paper linked to them. */
export async function link(pubmed, query, trials, namedLimit = NAMED_LIMIT) {
  const numbers = trials.map((t) => t.nct);
  const links = new Map(numbers.map((n) => [n, new Map()]));
  const add = (number, pmid, why) => {
    const found = links.get(number);
    if (!found.has(pmid)) found.set(pmid, new Set());
    found.get(pmid).add(why);
  };
  for (const trial of trials) {
    for (const [pmid, kind] of trial.references) {
      if (Object.prototype.hasOwnProperty.call(EVIDENCE, kind)) add(trial.nct, pmid, EVIDENCE[kind]);
    }
  }
  const carrying = new Set();
  for (let start = 0; start < numbers.length; start += BATCH) {
    const term = numbers.slice(start, start + BATCH).map((n) => `${n}[si]`).join(" OR ");
    const [count, ids] = await pubmed.search(term, ID_LIMIT);
    if (count !== ids.length) throw new eutils.PubMedError("too many papers carry these trial numbers to list");
    for (const id of ids) carrying.add(id);
  }
  const papers = entries(await pubmed.describe(sortedByInt([...carrying])));
  for (const [pmid, paper] of papers) {
    for (const number of paper.ncts) if (links.has(number)) add(number, pmid, CARRIED);
  }

  // The other direction: papers in the search naming trials the registry search missed.
  const [namedTotal, namedIds] = await pubmed.search(`(${query}) AND clinicaltrials.gov[si]`, namedLimit);
  const named = entries(await pubmed.describe(namedIds));
  const others = new Map();
  for (const pmid of namedIds) {
    for (const number of (named.get(pmid) ?? { ncts: [] }).ncts) {
      if (!links.has(number)) {
        if (!others.has(number)) others.set(number, []);
        others.get(number).push(pmid);
      }
    }
  }
  for (const [pmid, paper] of named) papers.set(pmid, paper);

  const linked = sortedByInt([...new Set([...links.values()].flatMap((found) => [...found.keys()]))]);
  const inside = await pubmed.matching(query, linked);
  for (const [pmid, paper] of entries(await pubmed.describe(linked.filter((p) => !papers.has(p))))) papers.set(pmid, paper);
  const groups = { retrieved: [], not_retrieved: [], no_paper: [] };
  for (const trial of trials) {
    const found = [...links.get(trial.nct)].map(([pmid, why]) => ({
      pmid, evidence: [...why].sort(cmpCodePoints), retrieved: inside.has(pmid) }));
    found.sort((a, b) => (Number(a.retrieved) === Number(b.retrieved) ? 0 : a.retrieved ? -1 : 1) ||
      (b.evidence.length - a.evidence.length) ||
      (() => { const x = intFromString(a.pmid), y = intFromString(b.pmid); return x < y ? 1 : x > y ? -1 : 0; })());
    const results = found.filter((f) => f.evidence.includes(EVIDENCE.RESULT));
    const missed = results.length > 0 && !results.some((f) => f.retrieved);
    const name = !found.length ? "no_paper" : missed || !found[0].retrieved ? "not_retrieved" : "retrieved";
    groups[name].push({ ...trial, papers: found });
  }
  return { groups, papers, other_trials: others, named_total: namedTotal, named_read: namedIds.length };
}
