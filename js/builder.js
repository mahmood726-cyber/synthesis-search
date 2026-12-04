// The line-by-line editor's logic. The strategy TEXT stays the only truth: every action here
// returns new Ovid lines, and the page re-reads them with the same parser and translator as a paste.
// Nothing here makes a PubMed query.
import * as ovid from "./ovid.js";

/** The line numbers a parsed line refers to (a range such as 'or/1-3' is already expanded to refs). */
function refsOf(line) {
  return line.error || !line.node ? [] : ovid.walk(line.node).filter((n) => n instanceof ovid.Ref).map((n) => n.line);
}

/** Lines (1-based numbers) that no later line refers to, and so can be removed on their own. */
export function removable(lines) {
  const parsed = ovid.parse(lines);
  const used = new Set();
  for (const l of parsed) for (const r of refsOf(l)) used.add(r);
  // A line that cannot be read might refer to anything after... or before it: only lines with no
  // unreadable line after them can go.
  const out = [];
  for (let n = 1; n <= lines.length; n++) {
    if (!used.has(n) && !parsed.slice(n).some((l) => l.error)) out.push(n);
  }
  return out;
}

/** A parse tree as plain data, with every line reference passed through `map`. */
function plain(node, map) {
  if (node === null || node === undefined) return null;
  if (Array.isArray(node)) return node.map((x) => plain(x, map));
  if (typeof node !== "object") return node;
  const out = { t: node.constructor.name };
  for (const [k, v] of Object.entries(node)) {
    out[k] = node instanceof ovid.Ref && k === "line" ? map(v) : plain(v, map);
  }
  return out;
}

// A number followed by a field label (2020.yr.) is a term, not a line number.
const INT = /(?<![\w.])\d+(?![\w])(?!\.[a-z])/g;

/** Rewrite the line numbers in `text` (outside quotes, not distances like adj3) through `map`. */
export function renumberText(text, map) {
  let out = "", quoted = false, i = 0;
  while (i < text.length) {
    const ch = text[i];
    if (ch === '"') { quoted = !quoted; out += ch; i++; continue; }
    if (!quoted) {
      INT.lastIndex = i;
      const m = INT.exec(text);
      if (m && m.index === i && !/adj$/i.test(text.slice(0, i))) {
        out += String(map(Number(m[0]))); i += m[0].length; continue;
      }
    }
    out += ch; i++;
  }
  return out;
}

/**
 * Remove line `n`. Only a line no later line uses can go; every later line is renumbered, and the
 * result is checked: each rewritten line must parse to the same tree as before, numbers aside.
 * Returns {lines} or {error}.
 */
export function removeLine(lines, n) {
  if (!Number.isInteger(n) || n < 1 || n > lines.length) return { error: `there is no line ${n}` };
  if (lines.length === 1) return { error: "this is the only line" };
  if (!removable(lines).includes(n)) return { error: `line ${n} is used by a later line, so it cannot be removed on its own` };
  const map = (k) => (k > n ? k - 1 : k);
  const before = ovid.parse(lines);
  const out = [];
  for (let k = 0; k < lines.length; k++) {
    if (k + 1 === n) continue;
    // A line that refers to no other line holds no line numbers, whatever digits it contains.
    out.push(k + 1 < n || !refsOf(before[k]).length ? lines[k] : renumberText(lines[k], map));
  }
  const after = ovid.parse(out);
  for (let k = 0; k < out.length; k++) {
    const old = before[k + (k + 1 >= n ? 1 : 0)];
    const now = after[k];
    if (!!old.error !== !!now.error ||
        JSON.stringify(plain(old.node, map)) !== JSON.stringify(plain(now.node, (x) => x))) {
      // An unread line may only differ in its message; a read line must match exactly.
      if (!old.error) return { error: "the later lines could not be renumbered safely; edit the text instead" };
    }
  }
  return { lines: out };
}

/** The Ovid text that joins lines. 'not' takes exactly two (keep, then drop). */
export function combineText(numbers, op) {
  const picked = [...new Set(numbers)].sort((a, b) => a - b);
  if (op === "not") {
    if (numbers.length !== 2) return { error: "NOT needs exactly two lines: the one to keep, then the one to remove" };
    return { text: `${numbers[0]} not ${numbers[1]}` };
  }
  if (op !== "and" && op !== "or") return { error: "choose AND, OR or NOT" };
  if (picked.length < 2) return { error: "tick at least two lines to join" };
  return { text: picked.join(` ${op} `) };
}

/** Add a combining line to the end. */
export function addCombined(lines, numbers, op) {
  const made = combineText(numbers, op);
  if (made.error) return made;
  if (numbers.some((k) => !Number.isInteger(k) || k < 1 || k > lines.length)) return { error: "a ticked line does not exist" };
  return { lines: [...lines, made.text] };
}

/** Add a line of the user's own words at the end. */
export function addLine(lines, text) {
  const t = String(text || "").trim();
  if (!t) return { error: "type a search line first" };
  if (/[\r\n]/.test(t)) return { error: "one line at a time" };
  if (t.length > ovid.MAX_LINE) return { error: "that line is too long" };
  return { lines: [...lines, t] };
}

const TOKEN = new RegExp([
  String.raw`(?<quote>"[^"]*"?)`,
  String.raw`(?<op>\b(?:adj\d*|or|and|not)\b)`,
  String.raw`(?<heading>\bexp\b|(?<=\S)/(?:[a-z]{2}(?:,[a-z]{2})*)?(?=\s|$|\)))`,
  String.raw`(?<tag>\.(?:[a-z]{2}(?:,[a-z]{2})*)\.)`,
  String.raw`(?<ref>(?<![\w.])\d+(?![\w.]))`,
  String.raw`(?<paren>[()])`,
].join("|"), "gi");

/**
 * An Ovid line cut into [{text, kind}] for colouring: operators, headings, field labels, line
 * numbers (only in lines that join lines), brackets, quoted phrases. Joining the texts gives the
 * line back exactly, so nothing is ever lost or changed by the colouring.
 */
export function highlight(text, joins = false) {
  const out = [];
  let last = 0;
  for (const m of text.matchAll(TOKEN)) {
    const kind = Object.entries(m.groups).find(([, v]) => v !== undefined)[0];
    if (m.index > last) out.push({ text: text.slice(last, m.index), kind: "plain" });
    out.push({ text: m[0], kind: kind === "ref" && !joins ? "plain" : kind });
    last = m.index + m[0].length;
  }
  if (last < text.length) out.push({ text: text.slice(last), kind: "plain" });
  return out;
}
