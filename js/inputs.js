// Port of allsearch/inputs.py: read what a person types or saves (a strategy, a PMID list).
import { normalise } from "./ovid.js";
import { SP, NSP, DIG, pyStrip, isSpace, splitlines, cpSlice, pyRepr, pyInt } from "./pystr.js";

const rx = (src, flags = "u") => new RegExp(src, flags);
const full = (src, flags = "u") => new RegExp(`^(?:${src})$`, flags);

// A bullet copied from a document in front of a line.
const BULLET = rx(String.raw`^(?:[•▪◦‣·●-]|>+)${SP}+`); // or an email quote
// A result count at the end of a line: "(1,234)", or digits after a space or tab.
const COUNT = rx(String.raw`${SP}\(?(?:${DIG}{1,3}(?:,${DIG}{3})+|${DIG}+)\)?$`);
// The form journals print. On every line it can only be a count, so it is removed.
const PRINTED_COUNT = rx(String.raw`${SP}+\(${SP}*(?:${DIG}{1,3}(?:,${DIG}{3})+|${DIG}+)${SP}*\)$`);
// Ovid's results table copied whole: number, tab, line, tab, count.
const TABBED_ROW = full(String.raw`#?${DIG}+[.)]?\t.+\t${SP}*(?:${DIG}{1,3}(?:,${DIG}{3})+|${DIG}+)`);
const TABBED_COUNT = rx(String.raw`\t${SP}*(?:${DIG}{1,3}(?:,${DIG}{3})+|${DIG}+)$`);

// Ovid's results table may carry a "Type" column after the count.
const TYPE_COLUMN = full(String.raw`(?<row>#?${DIG}+[.)]?\t.+\t${SP}*(?:${DIG}{1,3}(?:,${DIG}{3})+|${DIG}+))\t${SP}*(?:Advanced|Basic)`, "iu");
// What Ovid prints above a saved or copied search history.
const STRATEGY_TITLE = full(String.raw`search${SP}+strategy${SP}*:?`, "iu");
const RULE = full(String.raw`-{5,}`);
const HEADER = full(String.raw`database${SP}*:.*|search${SP}+strategy${SP}*:?|-{5,}|ovid${SP}+medline\b.*|medline\b.*<.*>|#${SP}+searches${SP}+results(?:${SP}+(?:type|actions|annotations))*`, "iu");

// A typed line number: "1 text", "1. text", "1) text", "1: text", "#1 text".
const NUMBER = full(String.raw`(?<hash>#)?(?<n>${DIG}{1,4})(?<mark>[.):]${SP}+|${SP}+)(?<rest>${NSP}.*)`);
// "1.exp Asthma/" or "3.1 or 2". Digits after the dot are otherwise a decimal.
const TIGHT = full(String.raw`(?<n>${DIG}{1,4})[.)](?<rest>[A-Za-z(*"'].*|${DIG}+(?:${SP}+(?:and|or|not)${SP}+${DIG}+)+)`, "iu");
const NOTE_LINE = full(String.raw`\[.*\]`); // an author's note on a line of its own
// "1 or 2" joins two lines; it is not line 1 holding "or 2".
const JOINS = rx(String.raw`^(?:and|or|not|adj${DIG}*)${SP}+#?${DIG}+(?![${DIG}-])`, "iu");

// Mirrors _numbered: [number, rest, marked] if the line starts with what may be its number.
function numbered(line, position) {
  let match = NUMBER.exec(line);
  if (match) {
    const g = match.groups;
    const plain = isSpace(g.mark) && !g.mark.includes("\t");
    if (isSpace(g.mark) && JOINS.test(g.rest)) return null;
    return [Number(pyInt(g.n)), g.rest, Boolean(g.hash) || !plain];
  }
  match = TIGHT.exec(line);
  if (match && Number(pyInt(match.groups.n)) === position) return [position, match.groups.rest, false];
  return null;
}

// Mirrors _typed: normalised, trimmed, bullet-free, non-empty lines.
function allLines(text) {
  const lines = splitlines(text).map((l) => pyStrip(pyStrip(normalise(l)).replace(BULLET, "")));
  return lines.filter((l) => l);
}

// Mirrors _without_header: only when what follows is numbered 1, 2, 3.
function withoutHeader(lines) {
  let start = 0;
  for (let i = 1; i < lines.length; i++) {
    if (RULE.test(lines[i]) && STRATEGY_TITLE.test(lines[i - 1])) start = i + 1;
  }
  while (start < lines.length && HEADER.test(lines[start])) start += 1;
  const rest = lines.slice(start).filter((l) => !NOTE_LINE.test(l));
  const fits = rest.length > 0 && rest.every((l, k) => {
    const f = numbered(l, k + 1);
    return f !== null && f[0] === k + 1;
  });
  return start && fits ? lines.slice(start) : lines;
}

function typed(text) {
  const lines = withoutHeader(allLines(text));
  const rows = lines.map((l) => TYPE_COLUMN.exec(l));
  if (lines.length > 1 && rows.every(Boolean)) return rows.map((m) => m.groups.row);
  return lines;
}

/** How many header lines strategyLines takes off the top. */
export function headersRemoved(text) {
  return allLines(text).length - typed(text).length;
}

/** The pattern of the counts on every line, or null if these are not all counts. */
function countForm(lines) {
  if (lines.length < 2) return null;
  if (lines.every((l) => PRINTED_COUNT.test(l))) return PRINTED_COUNT;
  if (lines.every((l) => TABBED_ROW.test(l))) return TABBED_COUNT;
  return null;
}

/** How many lines had a result count that strategyLines takes off. */
export function countsRemoved(text) {
  const lines = typed(text);
  return countForm(lines) ? lines.length : 0;
}

/** Drop unnumbered note lines from a strategy whose other lines all carry numbers. */
function withoutNotes(lines) {
  const rest = lines.filter((l) => !NOTE_LINE.test(l));
  const ok = rest.length > 0 && rest.every((l, k) => numbered(l, k + 1));
  return ok ? rest : lines;
}

/** How many note lines strategyLines takes out of a numbered strategy. */
export function notesRemoved(text) {
  const lines = typed(text);
  return lines.length - withoutNotes(lines).length;
}

/**
 * One strategy line per text line, with typed line numbers checked and removed.
 * Throws Error (Python ValueError) when numbers look meant but do not fit.
 */
export function strategyLines(text) {
  let lines = typed(text);
  if (!lines.length) throw new Error("the strategy is empty");
  lines = withoutNotes(lines);
  const form = countForm(typed(text));
  if (form) lines = lines.map((l) => l.replace(form, ""));
  if (lines.length > 1 && lines.every((l) => COUNT.test(l))) {
    throw new Error("every line ends with a number: these look like Ovid's result counts. Remove " +
      "the number at the end of each line.");
  }
  const found = lines.map((l, k) => numbered(l, k + 1));
  const fits = found.map((f, k) => f !== null && f[0] === k + 1);
  if (fits.every(Boolean)) return found.map((f) => pyStrip(f[1]));
  const present = found.filter((f) => f !== null);
  const meant = present.some((f) => f[2]) || (present.length > 1 && 2 * present.length > lines.length);
  if (!meant) return lines;
  const position = fits.indexOf(false) + 1;
  const line = lines[position - 1], number = found[position - 1];
  const what = number === null ? "has no line number although other lines do" : `is numbered ${number[0]}`;
  throw new Error(
    `line numbers do not fit: text line ${position} (${pyRepr(cpSlice(line, 0, 40))}) ${what}. Number every ` +
    "line 1, 2, 3 with nothing missing, or remove all the numbers. A heading, or a line " +
    "wrapped onto two, causes this.");
}

/** One PMID per line, optionally written 'PMID: 123'. Anything else is an error. */
export function pmids(text, where = "the PMID list") {
  const out = [];
  // Numbers, "PMID: 123" or PubMed links. Several on a row need five digits or more each,
  // so that "21,835,638" is not read as three studies.
  const link = rx(String.raw`https?://(?:pubmed\.ncbi\.nlm\.nih\.gov|(?:www\.)?ncbi\.nlm\.nih\.gov/pubmed)/` +
    String.raw`([0-9]{1,9})/?(?:\?(?:(?!${SP}|[,;]).)*)?(?!(?!${SP}|[,;]).)`, "giu");
  const label = rx(String.raw`PMID${SP}*:?${SP}*`, "giu");
  const between = rx(String.raw`(?:${SP}|[,;])+`, "u");
  splitlines(text).forEach((raw, k) => {
    const found = raw.replace(link, "$1").replace(label, " ").split(between).filter(Boolean);
    const whole = full(String.raw`${DIG}{${found.length > 1 ? 5 : 1},9}`);
    if (!found.every((part) => whole.test(part))) {
      throw new Error(`${where}, row ${k + 1}: not a PMID: ${pyRepr(cpSlice(pyStrip(raw), 0, 60))}`);
    }
    out.push(...found);
  });
  return out;
}
