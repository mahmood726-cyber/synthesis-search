// Port of allsearch/words.py: words on missed studies that the strategy does not search.
import * as ovid from "./ovid.js";

export const LIMIT = 8;
const STEM = 5;
const COMMON = new Set(`
about after also among analysis because been before being between blind both case cases cohort
compare compared comparing comparison conclusion conclusions control controlled controls could data
days design double during each effect effective effectiveness effects efficacy either evaluate
evaluated evaluation evidence first follow followed following from group groups have however into
meta method methods month months more most multicenter multicentre objective observational only
other outcome outcomes over patient patients placebo primary prospective random randomised
randomized randomly receive received receiving report reported research response result results
retrospective review safety significant significantly studies study subjects systematic than that
their there these this those three through treated treatment treatments trial trials under using
versus weeks were when where which while with within without year years
`.trim().split(/\s+/));

function* terms(node, table = null, seen = new Set()) {
  if (node instanceof ovid.Term) yield node;
  else if (node instanceof ovid.Ref) {
    if (table !== null && !seen.has(node.line)) {
      seen.add(node.line);
      yield* terms(table.get(node.line).node, table, seen);
    }
  } else if (node instanceof ovid.Not) yield* terms(node.keep, table, seen);
  else if (node instanceof ovid.UnsupportedLimit) yield* terms(node.child, table, seen);
  else if (node instanceof ovid.Bool || node instanceof ovid.Adj) {
    for (const part of node.parts) yield* terms(part, table, seen);
  }
}

/**
 * Line numbers that filter by study design: a publication type naming trials, under them.
 * Nothing is suggested for these. A topic term added there lets any kind of study through.
 */
export function trialFilters(strategy) {
  const table = new Map(ovid.parse(strategy).map((l) => [l.number, l]));
  const out = new Set();
  for (const [number, line] of table) {
    for (const t of terms(line.node, table)) {
      if (t.fields.includes("pt") && t.text.toLowerCase().includes("trial")) out.add(number);
    }
  }
  return out;
}

const writtenWords = (term) => term.text.toLowerCase().match(/[a-z0-9*$?#]+/g) || [];

/** What a written word matches: * and $ any ending, ? at most one letter, # one letter. */
function pattern(word) {
  let out = "";
  for (const c of word) {
    out += c === "*" || c === "$" ? "[a-z0-9]*" : c === "?" ? "[a-z0-9]?" : c === "#" ? "[a-z0-9]" : c;
  }
  if (/[*$]$/.test(word)) out += "[0-9]*";
  return new RegExp(`^(?:${out})$`);
}

const stem = (word) => word.split(/[*$?#]/)[0];

function otherForm(word, stems) {
  for (const base of stems) {
    const need = Math.max(STEM, base.length - 3);
    if (base.length >= STEM && word.length >= need && word.slice(0, need) === base.slice(0, need)) return true;
  }
  return false;
}

const tokens = (study, parts) =>
  new Set(parts.map((p) => study[p] || "").join(" ").toLowerCase().match(/[a-z][a-z0-9]*/g) || []);

const ranked = (found) => [...found].sort((a, b) => (b[1] - a[1]) || (a[0] < b[0] ? -1 : 1)).slice(0, LIMIT);

/** [[line, studies it stops, [[word, studies]] other forms, [[word, studies]] other words]]. */
export function words(report) {
  const lines = ovid.parse(report.strategy);
  const table = new Map(lines.map((l) => [l.number, l]));
  const searched = new Set();
  for (const line of lines) for (const t of terms(line.node)) for (const w of writtenWords(t)) searched.add(w);
  const patterns = [...searched].map(pattern);
  const studies = new Map(report.missed.map((s) => [s.pmid, s]));
  const stopped = new Map();
  for (const block of report.blocks) {
    if (!(block.wanted && block.blocks.length)) continue;
    if (!stopped.has(block.line)) stopped.set(block.line, new Set());
    for (const p of block.blocks) stopped.get(block.line).add(p);
  }
  const out = [];
  for (const [number, pmids] of stopped) {
    const stems = new Set();
    for (const t of terms(table.get(number).node, table)) for (const w of writtenWords(t)) stems.add(stem(w));
    const forms = new Map(), others = new Map();
    for (const pmid of pmids) {
      const study = studies.get(pmid) || {};
      const named = tokens(study, ["title", "keywords"]);
      for (const word of tokens(study, ["title", "keywords", "abstract"])) {
        if (word.length < 4 || patterns.some((p) => p.test(word))) continue;
        if (otherForm(word, stems)) forms.set(word, (forms.get(word) || 0) + 1);
        else if (named.has(word) && !COMMON.has(word)) others.set(word, (others.get(word) || 0) + 1);
      }
    }
    out.push([number, pmids.size, ranked(forms), ranked(others)]);
  }
  return out;
}
