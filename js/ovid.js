// Port of allsearch/ovid.py: parse Ovid MEDLINE strategy lines into a query tree.
// Anything not understood throws StrategyError for that line (recorded as line.error).
import {
  SP, NSP, DIG, WORD, pyStrip, stripChars, splitWS, cpLen, cpSlice, pyRepr, pyInt,
  isDecimal, pyRstrip,
} from "./pystr.js";

// ---- patterns (Python re -> JS; scoped (?i:) spelled out by using the i flag, which is
// equivalent here because every part of those patterns is case-insensitive) --------------
const F = "ti|ab|tw|mp|pt|fs|xs|sh|af|kw|kf|ed|rn|ot|hw|nm|au|yr|dp|dt|dc|ep|ez"; // FIELDS
const SUFFIX_SRC = String.raw`\.(?:${F})(?:,${SP}*(?:${F})(?![A-Za-z]))*,?\.?(?=${SP}|\)|\(|$)`;
const SUFFIX = new RegExp(SUFFIX_SRC, "iu");

const rx = (src, flags = "iu") => new RegExp(src, flags);
const full = (src, flags = "iu") => new RegExp(`^(?:${src})$`, flags);

// Looks like a field label but was not read as one.
const UNREAD_LABEL = rx(String.raw`\.[a-z]{2}(?:,${SP}*[a-z]{2})*[.,]?$`);
// A field label stuck to other text: typing or copying damage.
const GLUED = rx(String.raw`\.(?:${F})(?:,[a-z]{2,5})*[.,]|\.[a-z]{2}(?:,[a-z]{2,5})+[.,]*$|\.[a-z]{2}\.[.,]+$`);
// Typing and copying put these where Ovid has plain quotes and hyphens.
const PLAIN = new Map([
  ["“", '"'], ["”", '"'], ["‘", "'"], ["’", "'"], ["‐", "-"],
  ["‑", "-"], ["‒", "-"], ["–", "-"], ["—", "-"], ["−", "-"],
  ["∗", "*"],
  // Turkish dotted and dotless i: see the note in allsearch/ovid.py.
  ["\u0130", "I"], ["\u0131", "i"]]);
const PLAIN_RE = /[“”‘’‐‑‒–—−∗\u0130\u0131]/g;
// A field label that is no Ovid label ("asthma.tiab.") was searched as a word.
const MISTYPED = rx(String.raw`\.[a-z]{2,10}(?:[,&][a-z]{2,10})+\.?$|\.[a-z]{2,10}\.$|\.(?:tiab|title|abstract|abs|mesh)$`);
const PUBMED_TAG = rx(String.raw`\[(?:tiab|ti|mh|mesh|majr|pt|tw|all|au|dp|sh|nm|ot|pa|la)(?!${WORD})`);
// EBSCO and Cochrane Library forms, in capitals as those services print them.
const OTHER_DATABASE = rx(
  String.raw`(?:^|[${SP.slice(1, -1)}(])(?:TI|AB|MH|SU|TX|TS)${SP}+[\p{L}\p{N}_"(]|${SP}(?:NEAR|NEXT)(?:/${DIG}+)?${SP}`, "u");
// "AND#" or "or*": an operator with a stray mark was searched as a word.
const DAMAGED_OPERATOR = full(String.raw`(?:and|or|not)[#?*$:]+`);
const QUESTION = full(String.raw`(?:is|are|does|do|can|could|should|would|how|what|which|why|has|have)(?:${SP}+${NSP}+){3,}`);
// Ovid's own note of what .mp. covers, copied along with the line.
const MP_NOTE_SRC = String.raw`${SP}*\[mp=[^\[\]]*\]`;
const MP_NOTE = rx(MP_NOTE_SRC);
const MP_NOTE_ALL = rx(MP_NOTE_SRC, "giu");
const PAGE_LINE = full(String.raw`page${SP}+${DIG}+(?:${SP}+of${SP}+${DIG}+)?`);
const TOKEN = rx(
  String.raw`${SP}*(?:` +
  String.raw`(?<suffix>${SUFFIX_SRC})|` +
  String.raw`(?<quoted>"[^"]*")|` +
  String.raw`(?<slash>/(?:(?!or(?![A-Za-z]))(?<sub>[a-z]{2}(?:,${SP}*(?!(?:or|and)(?!${WORD}))[a-z]{2}(?![a-z]))*)(?![A-Za-z]))?(?:${SP}*\[[^\]]*\])?)|` +
  String.raw`(?<open>\()|(?<close>\))|` +
  String.raw`(?<word>(?:(?!${SUFFIX_SRC})[^${SP.slice(1, -1)}()"/])+))`, "iuy");
const BOOLEAN = ["and", "or", "not"];
const ADJ = rx(String.raw`^adj(${DIG}*)$`);

// A line that only joins earlier lines, followed by the author's note in brackets.
const ANNOTATED = full(
  String.raw`((?:or|and)${SP}*/${SP}*[${DIG},\-${SP.slice(1, -1)}#]*${DIG}|#?${DIG}+(?:${SP}+(?:and|or|not)${SP}+#?${DIG}+)*)${SP}*\[[^\[\]]*\]`);
// Duplicate removal changes nothing in PubMed, which lists each record once.
const DEDUPLICATE = full(String.raw`remove${SP}+duplicates${SP}+from${SP}+#?(${DIG}+)`);
// Other Ovid commands. Searched as words, one of these silently emptied a search.
const COMMAND = full(
  String.raw`(?:remove|limit|sort|rank|purge|keep|from)${SP}[^./]*${DIG}[^./]*|\.\.[a-z].*|dedup(?!${WORD})[^./]*|use${SP}+[a-z]{3,6}`);
// A pasted title above a strategy would shift every line reference.
const HEADING_LINE = full(
  String.raw`(?:ovid(?!${WORD})[^./]*|medline${SP}+(?:ovid|all|and|in-process|<)[^./]*|database${SP}*:.*|(?:medline(?:${SP}*\(ovid\))?${SP}+)?search${SP}+strategy(?!${WORD})[^./]*)`);
// A whole line that may be one heading whose name holds "and" or "or".
const SPLIT_HEADING = full(
  String.raw`(?<before>(?:exp${SP}+)?\*?)${SP}*(?<name>[^"()./*]+?)${SP}*(?<after>/(?:${SP}*[a-z]{2}(?:${SP}*,${SP}*[a-z]{2})*)?)`);

const SLASH_IN_TEXT = ("a '/' here is read as the end of a subject heading, inside text: if it is " +
  "part of a word, put that word in quotation marks");

export const NOT_A_LINE_NUMBER = "so a number in it is not read as a line number: check for a missing " +
  "'and' or 'or'";

export class StrategyError extends Error {
  constructor(message) { super(message); this.name = "StrategyError"; }
}

// Mirrors _quoting_advice.
function quotingAdvice(line) {
  const match = SPLIT_HEADING.exec(line);
  if (!match) return "";
  const name = match.groups.name;
  const parts = name.split(rx(String.raw`(?<!${WORD})(?:and|or)(?!${WORD})`));
  if (parts.length < 2 || parts.some((p) => full(String.raw`${SP}*(?:#?${DIG}+)?${SP}*`).test(p))) return "";
  if (rx(String.raw`(?<!${WORD})exp(?!${WORD})`).test(name)) return "";
  return ('a heading containing "and" or "or" must be in quotation marks. If this line ' +
    `names one heading, write: ${match.groups.before}"${name}"${match.groups.after}`);
}

/** Undo what copying does to characters; invisible ones are removed. Tabs are kept. */
export function normalise(text) {
  text = text.normalize("NFKC").replace(PLAIN_RE, (c) => PLAIN.get(c));
  return text.replace(/\p{Cf}/gu, "");
}

// ---- node classes (frozen dataclasses in Python) ---------------------------------------
export class Term { constructor(text, fields = []) { this.text = text; this.fields = fields; } }
export class Heading {
  constructor(name, explode = false, major = false, subheadings = []) {
    this.name = name; this.explode = explode; this.major = major; this.subheadings = subheadings;
  }
}
export class Ref { constructor(line) { this.line = line; } }
export class Bool { constructor(op, parts) { this.op = op; this.parts = parts; } }
export class Not { constructor(keep, drop) { this.keep = keep; this.drop = drop; } }
export class Adj { constructor(distance, parts) { this.distance = distance; this.parts = parts; } }
export class Dates { constructor(field, start, end) { this.field = field; this.start = start; this.end = end; } }
export class UnsupportedLimit { constructor(child, text) { this.child = child; this.text = text; } }
export class Line {
  constructor(number, text) { this.number = number; this.text = text; this.node = null; this.error = ""; this.notes = []; }
}

/** getattr(node, "fields", ()) */
export function fieldsOf(node) { return node instanceof Term ? node.fields : []; }

// Mirrors _tokens: returns [kind, value, extra] triples.
function tokens(text) {
  let position = 0;
  const out = [];
  text = pyRstrip(text);
  while (position < text.length) {
    TOKEN.lastIndex = position;
    const m = TOKEN.exec(text);
    if (!m || m.index + m[0].length === position) {
      throw new StrategyError(`cannot read from: ${pyRepr(cpSlice(text.slice(position), 0, 30))}`);
    }
    const kind = ["suffix", "quoted", "slash", "open", "close", "word"].find((k) => m.groups[k] !== undefined);
    const extra = kind === "slash" ? (m.groups.sub !== undefined ? m.groups.sub : null) : null;
    out.push([kind, m.groups[kind], extra]);
    position = m.index + m[0].length;
  }
  return out;
}

function operator(token) {
  if (token == null || token[0] !== "word") return null;
  const word = token[1].toLowerCase();
  if (BOOLEAN.includes(word)) return word;
  return ADJ.test(word) ? "adj" : null;
}

const REF_RE = full(String.raw`#?${DIG}+`);

class Parser {
  constructor(toks, number) {
    this.tokens = toks; this.i = 0; this.number = number;
    this.numbered = new Set(); // unquoted phrases holding a bare number
  }
  peek() { return this.i < this.tokens.length ? this.tokens[this.i] : null; }
  take() { const t = this.peek(); this.i += 1; return t; }

  expression() {
    const parts = [this.adjacency()], operators = [];
    while (BOOLEAN.includes(operator(this.peek()))) {
      operators.push(operator(this.take()));
      parts.push(this.adjacency());
    }
    if (!operators.length) return parts[0];
    const onlyOr = operators.every((o) => o === "or");
    if (operators.includes("or") && !onlyOr) {
      throw new StrategyError("mixes OR with AND/NOT without brackets: order is ambiguous");
    }
    if (onlyOr) return new Bool("or", parts);
    let node = parts[0];
    operators.forEach((op, k) => {
      const part = parts[k + 1];
      if (op === "not") node = new Not(node, part);
      else if (node instanceof Bool && node.op === "and") node = new Bool("and", [...node.parts, part]);
      else node = new Bool("and", [node, part]);
    });
    return node;
  }

  adjacency() {
    const parts = [this.operand()];
    let distance = 0;
    while (operator(this.peek()) === "adj") {
      const size = ADJ.exec(this.take()[1])[1];
      if (size && pyInt(size) === 0n) {
        throw new StrategyError("adj0 has no meaning here: use adj1 for neighbouring words");
      }
      distance = Math.max(distance, Number(size ? pyInt(size) : 1n));
      parts.push(this.operand());
    }
    if (parts.length === 1) return parts[0];
    let node = new Adj(distance, parts);
    const last = parts[parts.length - 1];
    if (last instanceof Term && last.fields.length &&
        parts.slice(0, -1).every((p) => !fieldsOf(p).length)) {
      node = applyFields(node, last.fields);
    }
    return node;
  }

  operand() {
    let token = this.peek();
    if (token == null) throw new StrategyError("line ends where a term was expected");
    if (token[0] === "open") {
      this.take();
      const node = this.expression();
      const closing = this.take();
      if (closing == null || closing[0] !== "close") {
        if (walk(node).some((n) => n instanceof Heading)) throw new StrategyError(SLASH_IN_TEXT);
        throw new StrategyError("bracket is not closed");
      }
      return this.suffixed(node);
    }
    const words = [];
    let quoted = false;
    while ((token = this.peek()) && (token[0] === "word" || token[0] === "quoted") && !operator(token)) {
      quoted = quoted || token[0] === "quoted";
      if (token[0] === "word" && DAMAGED_OPERATOR.test(token[1])) {
        throw new StrategyError(`operator not understood: ${pyRepr(token[1])}`);
      }
      if (token[0] === "word" && PUBMED_TAG.test(token[1])) {
        throw new StrategyError(
          `this looks like PubMed syntax, which is not read here (${pyRepr(token[1])}): ` +
          "paste the Ovid MEDLINE strategy");
      }
      if (token[0] === "word" && (token[1].includes("[") || token[1].includes("]"))) {
        throw new StrategyError(`square brackets not understood: ${pyRepr(token[1])}`);
      }
      if (token[0] === "word" && (UNREAD_LABEL.test(token[1]) || GLUED.test(token[1]) || MISTYPED.test(token[1]))) {
        throw new StrategyError(`field label not understood: ${pyRepr(token[1])}`);
      }
      if (token[0] === "quoted") {
        const inner = cpSlice(token[1], 1, cpLen(token[1]) - 1);
        if (inner !== pyStrip(inner) || !pyStrip(inner)) {
          throw new StrategyError(`quotation marks around spaces or an operator: ${pyRepr(token[1])}. A stray quotation mark ` +
            "can turn 'or' into part of a phrase");
        }
      }
      words.push(token[0] === "quoted" ? pyStrip(stripChars(token[1], '"')) : token[1]);
      this.take();
    }
    if (!words.length) {
      if (token && token[0] === "suffix") {
        throw new StrategyError(
          `a field label ${pyRepr(pyStrip(token[1]))} has no word before it: write the ` +
          "words first, as in asthma" + pyStrip(token[1]));
      }
      throw new StrategyError(`expected a term, found ${pyRepr(token ? token[1] : "nothing")}`);
    }
    if (this.peek() && this.peek()[0] === "slash") return this.heading(words, this.take()[2]);
    if (words.length > 1 && words[0].toLowerCase() === "limit" && REF_RE.test(words[1])) {
      throw new StrategyError("'limit' must be on a line of its own");
    }
    if (words[0].toLowerCase() === "exp") throw new StrategyError("'exp' used without a subject heading '/'");
    if (words.length === 1 && !quoted && REF_RE.test(words[0])) {
      if (!(this.peek() && this.peek()[0] === "suffix")) {
        const reference = pyInt(stripChars(words[0], "#", true, false));
        if (!(1n <= reference && reference < BigInt(this.number))) {
          const year = (reference >= 1800n && reference <= 2100n)
            ? ' If it is a year, use a line such as limit 1 to yr="2020 - 2022".' : "";
          throw new StrategyError(`refers to line ${reference}, which is not an earlier line.${year}`);
        }
        return new Ref(Number(reference));
      }
    }
    const text = words.filter((w) => w).join(" ");
    if (!text) throw new StrategyError("empty term");
    if (!quoted && words.length > 1 && words.some((w) => REF_RE.test(w))) this.numbered.add(text);
    return this.suffixed(new Term(text));
  }

  heading(words, subheadings) {
    const explode = words[0].toLowerCase() === "exp";
    if (explode) words = words.slice(1);
    let name = words.join(" ");
    const major = name.startsWith("*");
    name = pyStrip(stripChars(name, "*", true, false));
    if (!name) throw new StrategyError("subject heading has no name");
    const codes = subheadings ? subheadings.split(",").map((s) => pyStrip(s).toLowerCase()) : [];
    return new Heading(name, explode, major, codes);
  }

  suffixed(node) {
    const token = this.peek();
    if (!token || token[0] !== "suffix") return node;
    this.take();
    const names = stripChars(token[1], ".,").split(",")
      .filter((n) => stripChars(n, " .,")).map((n) => pyStrip(n).toLowerCase());
    return applyFields(node, names.map((n) => stripChars(n, ".")));
  }
}

/** Give a field list to every term inside node that has none of its own. */
function applyFields(node, fields) {
  if (node instanceof Term) return node.fields.length ? node : new Term(node.text, fields);
  if (node instanceof Bool) return new Bool(node.op, node.parts.map((p) => applyFields(p, fields)));
  if (node instanceof Adj) return new Adj(node.distance, node.parts.map((p) => applyFields(p, fields)));
  if (node instanceof Not) return new Not(applyFields(node.keep, fields), applyFields(node.drop, fields));
  if (node instanceof Heading) throw new StrategyError(SLASH_IN_TEXT);
  throw new StrategyError("a field label cannot be applied to line numbers");
}

/** Every node of a tree, parent first (Python generator _walk), as an array. */
export function walk(node) {
  const out = [node];
  if (node instanceof Bool || node instanceof Adj) for (const c of node.parts) out.push(...walk(c));
  if (node instanceof Not) { out.push(...walk(node.keep)); out.push(...walk(node.drop)); }
  if (node instanceof UnsupportedLimit) out.push(...walk(node.child));
  return out;
}
export const _walk = walk;

const ENTRY = full(String.raw`ed${SP}*=${SP}*"?${SP}*(${DIG}{8})${SP}*-${SP}*(${DIG}{8})${SP}*"?`);
const YEAR = full(String.raw`yr${SP}*=${SP}*"?${SP}*(${DIG}{4})${SP}*-${SP}*(${DIG}{4}|current)${SP}*"?`);
const AND_SPLIT = rx(String.raw`${SP}+and${SP}+`);

function limit(match, number) {
  const target = pyInt(match[1]), spec = pyStrip(match[2]);
  if (!(1n <= target && target < BigInt(number))) {
    throw new StrategyError(`limits line ${target}, which is not an earlier line`);
  }
  const t = Number(target);
  const entry = ENTRY.exec(spec), year = YEAR.exec(spec);
  if (entry) {
    const [start, end] = [entry[1], entry[2]].map((d) => `${d.slice(0, 4)}/${d.slice(4, 6)}/${d.slice(6)}`);
    const okDate = (d) => Number(d.slice(0, 4)) >= 1000 && Number(d.slice(0, 4)) <= 3000 && Number(d.slice(5, 7)) >= 1 &&
      Number(d.slice(5, 7)) <= 12 && Number(d.slice(8)) >= 1 && Number(d.slice(8)) <= 31;
    if (!okDate(start) || !okDate(end) || start > end) {
      throw new StrategyError(`the date limit ${pyRepr(spec)} is not a possible date range`);
    }
    return new Bool("and", [new Ref(t), new Dates("ed", start, end)]);
  }
  if (year) {
    const end = year[2].toLowerCase() === "current" ? "3000" : year[2];
    if (!(Number(year[1]) >= 1000 && Number(year[1]) <= Number(end) && Number(end) <= 3000)) {
      throw new StrategyError(`the year limit ${pyRepr(spec)} is not a possible range`);
    }
    return new Bool("and", [new Ref(t), new Dates("yr", `${year[1]}/01/01`, `${end}/12/31`)]);
  }
  const named = stripChars(spec, "(). ").split(AND_SPLIT).map((part) => pyStrip(part).toLowerCase());
  if (named.length && named.every((p) => p === "english language" || p === "humans")) {
    const wanted = [...new Set(named)].map((p) =>
      p === "english language" ? new Term("english", ["la"]) : new Term("humans", ["sh"]));
    return new Bool("and", [new Ref(t), ...wanted]);
  }
  return new UnsupportedLimit(new Ref(t), spec);
}

function combine(match, number) {
  const op = match[1].toLowerCase(), spec = match[2];
  const refs = [];
  for (const chunk of spec.split(",")) {
    const bounds = chunk.split("-").map((b) => stripChars(pyStrip(b), "#", true, false));
    if (bounds.length > 2 || !bounds.every(isDecimal)) {
      throw new StrategyError(`cannot read line range ${pyRepr(pyStrip(chunk))}`);
    }
    const first = pyInt(bounds[0]), last = pyInt(bounds[bounds.length - 1]);
    if (!(1n <= first && first <= last && last < BigInt(number))) {
      throw new StrategyError(`range ${pyStrip(chunk)} refers to lines that are not earlier lines`);
    }
    for (let r = Number(first); r <= Number(last); r++) refs.push(r);
  }
  return new Bool(op, refs.map((r) => new Ref(r)));
}

// Is any bracket outside quotation marks without its partner?
function unpaired(text) {
  let depth = 0;
  for (const ch of text.replace(/"[^"]*"/g, "")) {
    depth += ch === "(" ? 1 : ch === ")" ? -1 : 0;
    if (depth < 0) return true;
  }
  return depth !== 0;
}

export const MAX_LINE = 10000; // characters
export const MAX_DEPTH = 60;   // brackets inside brackets

function depthOf(text) {
  let depth = 0, deepest = 0;
  for (const ch of text) {
    depth += ch === "(" ? 1 : ch === ")" ? -1 : 0;
    deepest = Math.max(deepest, depth);
  }
  return deepest;
}

const LIMIT_LINE = full(String.raw`limit${SP}+#?(${DIG}+)${SP}+to${SP}+(.+)`);
const COMBINE_SLASH = full(String.raw`(or|and)${SP}*/${SP}*([${DIG},\-${SP.slice(1, -1)}#]+)`);
const COMBINE_RANGE = full(String.raw`(or|and)${SP}+(${DIG}+${SP}*-${SP}*${DIG}+)`);
const USE_LINE = full(String.raw`use${SP}+[a-z]{3,6}`);
const FREQ_LINE = full(String.raw`freq${SP}*=.*`);
const TRAILING_DOT = new RegExp(String.raw`(?<=[${DIG}")])\.$`, "u");
const FIELD_LEFT = full(String.raw`\.?[a-z]{2}(?:,[a-z]{2})*\.`);

export function parseLine(text, number) {
  const line = new Line(number, text);
  if ((text.length > MAX_LINE && cpLen(text) > MAX_LINE) || depthOf(text) > MAX_DEPTH) {
    line.error = "the line is too long or its brackets are nested too deeply";
    return line;
  }
  let stripped = pyStrip(stripChars(splitWS(normalise(text)).join(" "), ";", false, true));
  if (MP_NOTE.test(stripped)) {
    stripped = pyStrip(stripped.replace(MP_NOTE_ALL, ""));
    line.notes.push("Ovid's [mp=...] explanation ignored");
  }
  stripped = stripped.replace(TRAILING_DOT, ""); // "1 and 2." joins lines 1 and 2
  let match;
  if ((match = ANNOTATED.exec(stripped))) {
    stripped = pyStrip(match[1]);
    line.notes.push("bracketed note ignored");
  }
  try {
    if ((match = LIMIT_LINE.exec(stripped))) {
      line.node = limit(match, number);
    } else if ((match = COMBINE_SLASH.exec(stripped))) {
      line.node = combine(match, number);
    } else if ((match = COMBINE_RANGE.exec(stripped))) {
      line.node = combine(match, number);
      line.notes.push("non-standard range syntax read as a line range");
    } else if ((match = DEDUPLICATE.exec(stripped))) {
      const target = pyInt(match[1]);
      if (!(1n <= target && target < BigInt(number))) {
        throw new StrategyError(`refers to line ${target}, which is not an earlier line`);
      }
      line.node = new Ref(Number(target));
      line.notes.push("removal of duplicates not needed: PubMed lists a record once");
    } else if (HEADING_LINE.test(stripped)) {
      throw new StrategyError(
        "this looks like a heading, not a search line: remove it, because it " +
        "would change which lines the numbers refer to");
    } else if (PAGE_LINE.test(stripped) || (REF_RE.test(stripped) && !line.notes.length)) {
      throw new StrategyError(
        "this looks like a page number, not a search line: remove it, because " +
        "it would change which lines the numbers refer to");
    } else if (stripped.startsWith("|") || stripped.startsWith(">")) {
      throw new StrategyError(
        "starts with a mark left over from copying (a table or a quoted email): remove it");
    } else if (unpaired(stripped)) {
      throw new StrategyError("a bracket has no partner: the line may be cut short or wrapped onto two");
    } else if ((stripped.split('"').length - 1) % 2 === 1) {
      throw new StrategyError("a quotation mark has no partner: the line may be cut short or a phrase left open");
    } else if (stripped.endsWith("?") && splitWS(stripped).length >= 4) {
      throw new StrategyError("this looks like a question, not an Ovid search line");
    } else if (!SUFFIX.test(stripped) && OTHER_DATABASE.test(stripped)) {
      throw new StrategyError("this looks like another database's syntax: paste an Ovid MEDLINE strategy");
    } else if (QUESTION.test(stripped) && !SUFFIX.test(stripped) && !/[/"]/.test(stripped)) {
      throw new StrategyError("this looks like a question, not an Ovid search line");
    } else if (USE_LINE.test(stripped)) {
      throw new StrategyError(
        "this chooses an Ovid database, which is not a search line: remove it, " +
        "because it would change which lines the numbers refer to (Synthesis Search " +
        "searches PubMed)");
    } else if (FREQ_LINE.test(stripped)) {
      throw new StrategyError(
        "'freq=' counts how often a word occurs in Ovid and has no PubMed " +
        "equivalent: write the line without it, or leave it out");
    } else if (COMMAND.test(stripped)) {
      throw new StrategyError(`Ovid command not understood: ${pyRepr(cpSlice(stripped, 0, 40))}`);
    } else {
      const parser = new Parser(tokens(stripped), number);
      const node = parser.expression();
      if (parser.peek() !== null) {
        const left = parser.peek()[1];
        if (FIELD_LEFT.test(left)) throw new StrategyError(`field label not understood: ${pyRepr(left)}`);
        throw new StrategyError(`unexpected ${pyRepr(left)}`);
      }
      const nodes = walk(node);
      const bare = nodes.filter((n) => n instanceof Term && !n.fields.length);
      if (bare.length && nodes.some((n) => n instanceof Heading)) {
        throw new StrategyError(
          "mixes subject headings with unlabelled words: a heading containing " +
          "'and' or 'or' may have been split");
      }
      const joins = nodes.some((n) => n instanceof Ref);
      for (const term of bare) {
        const numbers = splitWS(term.text).every((w) => REF_RE.test(w));
        if (parser.numbered.has(term.text) && (joins || numbers)) {
          line.notes.push(`searches ${pyRepr(term.text)} as words, ${NOT_A_LINE_NUMBER}`);
        }
      }
      line.node = node;
    }
  } catch (error) {
    if (!(error instanceof StrategyError)) throw error;
    line.error = quotingAdvice(stripped) || error.message;
  }
  return line;
}

export function parse(lines) {
  if (!lines || !lines.length) throw new StrategyError("empty strategy");
  const parsed = lines.map((text, k) => parseLine(text, k + 1));
  if (parsed.length > 1) {
    const last = parsed[parsed.length - 1];
    const unread = parsed.slice(0, -1).find((l) => l.error);
    if (unread && !last.error) {
      // An unread line may mean lines were split or added, so numbers cannot be trusted.
      last.node = null;
      last.error = `not searched because line ${unread.number} cannot be read: ${unread.error}`;
    } else if (!last.error && !walk(last.node).some((n) => n instanceof Ref)) {
      last.node = null;
      last.error = ("the last line does not join any earlier line, so the other lines would be " +
        "ignored: a strategy ends with a line such as '1 and 2'");
    }
  }
  return parsed;
}
