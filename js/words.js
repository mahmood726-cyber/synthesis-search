// Port of allsearch/words.py: words on missed studies that the strategy does not search.
import * as ovid from "./ovid.js";

export const LIMIT = 8;
// A word and another form of it leave the same root once one of these is taken off each.
const ENDINGS = ("ations ation ities ity ions ion ives ive ally ical als al ics ic ies ing ers er ed es is ia ae " +
  "y s e a").split(" ");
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

/** What is left of a word after each ending it has; the word itself counts. */
function roots(word) {
  const out = new Set([word]);
  for (const e of ENDINGS) {
    if (word.endsWith(e) && word.length - e.length >= (e === "s" || e === "es" ? 3 : 4)) out.add(word.slice(0, -e.length));
  }
  return out;
}

const tokens = (study, parts) =>
  new Set(parts.map((p) => study[p] || "").join(" ").toLowerCase().match(/[a-z][a-z0-9]*/g) || []);

const byText = (a, b) => (a < b ? -1 : a > b ? 1 : 0);

/** [[line, studies it stops, [[word, studies, the word of the line it is a form of]]]]. */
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
    const bases = new Set();
    for (const t of terms(table.get(number).node, table)) for (const w of writtenWords(t)) bases.add(stem(w));
    const here = new Map(); // root: the first word of the line, in order, that leaves it
    for (const base of [...bases].sort(byText)) {
      if (base.length < 3) continue;
      for (const root of roots(base)) if (!here.has(root)) here.set(root, base);
    }
    const found = new Map();
    for (const pmid of pmids) {
      for (const word of tokens(studies.get(pmid) || {}, ["title", "keywords", "abstract"])) {
        if (word.length < 3 || COMMON.has(word) || patterns.some((p) => p.test(word))) continue;
        const shared = [...roots(word)].filter((r) => here.has(r)).sort((a, b) => (b.length - a.length) || byText(a, b));
        if (shared.length) found.set(word, [(found.get(word) || [0])[0] + 1, here.get(shared[0])]);
      }
    }
    const ranked = [...found].sort((a, b) => (b[1][0] - a[1][0]) || byText(a[0], b[0])).slice(0, LIMIT);
    out.push([number, pmids.size, ranked.map(([word, [count, base]]) => [word, count, base])]);
  }
  return out;
}
