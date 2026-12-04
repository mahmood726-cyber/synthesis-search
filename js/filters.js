// Published search filters and simple limits, added to a strategy as ordinary Ovid lines.
// Nothing here makes a PubMed query: the lines go through the same parser and translator as a paste,
// so every difference from Ovid shows in the line list.
import * as ovid from "./ovid.js";
import { renumberText } from "./builder.js";

/**
 * Each filter is stored verbatim with where it came from. `sha256` is of the lines joined by "\n",
 * checked against a copy of the source page when the filter was added (see tests).
 */
export const FILTERS = [
  {
    id: "cochrane-rct-sensmax",
    name: "Cochrane RCT filter (sensitivity-maximising)",
    database: "Ovid MEDLINE",
    source: "Cochrane Handbook for Systematic Reviews of Interventions v6.3, Technical Supplement to Chapter 4",
    url: "https://tools.ovid.com/ovidgo/searches/view.php?id=2",
    retrieved: "2026-12-04",
    sha256: "00b2c82d35e4f3ce5b72697ebd55e0c3456bdc51e5677c7babf83a4d6618b7c6",
    lines: [
      "randomized controlled trial.pt.", "controlled clinical trial.pt.", "randomized.ab.", "placebo.ab.",
      "drug therapy.fs.", "randomly.ab.", "trial.ab.", "groups.ab.", "1 or 2 or 3 or 4 or 5 or 6 or 7 or 8",
      "exp animals/ not humans.sh.", "9 not 10",
    ],
    caveat: "Its sensitivity was measured on Ovid MEDLINE. What is searched here is its PubMed translation, which differs " +
      "(see the notes on its lines), so the published figures do not carry over.",
  },
  {
    id: "sign-rct-medline",
    name: "SIGN RCT filter (Medline)",
    database: "Ovid MEDLINE",
    source: "SIGN search filters: randomised controlled trials (adapted by SIGN from the Cochrane Collaboration RCT strategy)",
    url: "https://www.sign.ac.uk/assets/search-filters-randomised-controlled-trials.docx",
    retrieved: "2026-12-04",
    sha256: "3357cd3f056bc7d73b9cddcd1cc7308d7a264156b5bffee8933c3f304fbe29e5",
    lines: ["Randomized Controlled Trials as Topic/", "randomized controlled trial/", "Random Allocation/", "Double Blind Method/", "Single Blind Method/", "clinical trial/", "clinical trial, phase i.pt", "clinical trial, phase ii.pt", "clinical trial, phase iii.pt", "clinical trial, phase iv.pt", "controlled clinical trial.pt", "randomized controlled trial.pt", "multicenter study.pt", "clinical trial.pt", "exp Clinical Trials as topic/", "or/1-15", "(clinical adj trial$).tw", "((singl$ or doubl$ or treb$ or tripl$) adj (blind$3 or mask$3)).tw", "PLACEBOS/", "placebo$.tw", "randomly allocated.tw", "(allocated adj2 random$).tw", "or/17-22", "16 or 23", "case report.tw", "letter/", "historical article/", "or/25-27", "24 not 28"],
    caveat: "Written for Ovid MEDLINE; no sensitivity figure is claimed here. What is searched is its PubMed translation, which differs (see the notes on its lines).",
  },
  {
    id: "sign-sr-medline",
    name: "SIGN systematic reviews filter (Medline)",
    database: "Ovid MEDLINE",
    source: "SIGN search filters: systematic reviews (adapted by SIGN from the McMaster Health Information Research Unit filter; emphasises specificity)",
    url: "https://www.sign.ac.uk/assets/search-filters-systematic-reviews.docx",
    retrieved: "2026-12-04",
    sha256: "feaf55970237b04cc8c472e11b997fd869e46eb38e40466a58f70384147afa61",
    lines: ["Meta-Analysis as Topic/", "meta analy$.tw.", "metaanaly$.tw.", "Meta-Analysis/", "(systematic adj (review$1 or overview$1)).tw.", "exp Review Literature as Topic/", "or/1-6", "cochrane.ab.", "embase.ab.", "(psychlit or psyclit).ab.", "(psychinfo or psycinfo).ab.", "(cinahl or cinhal).ab.", "science citation index.ab.", "bids.ab.", "cancerlit.ab.", "or/8-15", "reference list$.ab.", "bibliograph$.ab.", "hand-search$.ab.", "relevant journals.ab.", "manual search$.ab.", "or/17-21", "selection criteria.ab.", "data extraction.ab.", "23 or 24", "Review/", "25 and 26", "Comment/", "Letter/", "Editorial/", "animal/", "human/", "31 not (31 and 32)", "or/28-30,33", "7 or 16 or 22 or 27", "35 not 34"],
    caveat: "Written for Ovid MEDLINE and tuned for specificity, so it will miss reviews. What is searched is its PubMed translation, which differs (see the notes on its lines).",
  },
];


/** Add a filter after the strategy, then a line that joins the strategy's last line with the filter's result. */
export function withFilter(lines, filterId) {
  const f = FILTERS.find((x) => x.id === filterId);
  if (!f) return { error: "unknown filter" };
  if (!lines.length) return { error: "add your search lines first; the filter narrows them" };
  const n = lines.length;
  // Parse the filter as a whole (its lines refer to each other) to see which lines hold line numbers.
  const parsed = ovid.parse(f.lines);
  const own = f.lines.map((t, k) => {
    const p = parsed[k];
    return !p.error && p.node && ovid.walk(p.node).some((x) => x instanceof ovid.Ref) ? renumberText(t, (j) => j + n) : t;
  });
  return { lines: [...lines, ...own, `${n} and ${n + f.lines.length}`], note: f };
}

/** Limits written as Ovid 'limit' lines on the last line. */
export function withLimit(lines, kind, from, to) {
  if (!lines.length) return { error: "add your search lines first" };
  const n = lines.length;
  if (kind === "humans") return { lines: [...lines, `limit ${n} to humans`] };
  if (kind === "english") return { lines: [...lines, `limit ${n} to english language`] };
  if (kind === "years") {
    const a = Number(from), b = Number(to);
    if (!Number.isInteger(a) || !Number.isInteger(b) || a < 1800 || b > 2100 || a > b) {
      return { error: "give two years, such as 2016 and 2024, the first not after the second" };
    }
    return { lines: [...lines, `limit ${n} to yr="${a}-${b}"`] };
  }
  return { error: "unknown limit" };
}
