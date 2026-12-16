// Port of allsearch/pubmed.py: compile a parsed strategy into a PubMed query.
// Every departure from the Ovid meaning is recorded as a Note.
import * as ovid from "./ovid.js";
import { shorter } from "./shrink.js";
import { SP, DIG, pyStrip, stripChars, splitWS, cpLen, pyRepr, pyReprList, isAlnum, isAlpha, cmpCodePoints } from "./pystr.js";

export const ALL = { name: "ALL" };   // "cannot express; treat as everything" (wanted side)
export const NONE = { name: "NONE" }; // "cannot express; treat as nothing" (excluded side)
export const MIN_STEM = 4;            // PubMed needs four characters before '*'
export const MAX_VARIANTS = 800;
export const MAX_QUERY = 1_000_000;   // characters
export const MAX_TRUNCATED = 256;
const UNREADABLE = /[:=!@^|~\\<>;%∗]/u; // not understood in a word
const STOPWORDS = new Set(["a", "an", "and", "as", "at", "by", "for", "from", "in", "into", "is", "it",
  "of", "on", "or", "the", "to", "with"]);

// Null-prototype tables so that "constructor" and the like are not found by `in`.
const table = (obj) => Object.assign(Object.create(null), obj);
export const SUBHEADINGS = table({
  ab: "abnormalities", ad: "administration and dosage", ae: "adverse effects",
  ag: "agonists", ai: "antagonists and inhibitors", an: "analysis", bl: "blood",
  ci: "chemically induced", co: "complications", de: "drug effects",
  df: "deficiency", dg: "diagnostic imaging", dh: "diet therapy", di: "diagnosis",
  dt: "drug therapy", ec: "economics", ed: "education", en: "enzymology",
  ep: "epidemiology", et: "etiology", ge: "genetics", hi: "history",
  im: "immunology", me: "metabolism", mi: "microbiology", mo: "mortality",
  mt: "methods", nu: "nursing", pa: "pathology", pc: "prevention and control",
  pd: "pharmacology", ph: "physiology", pk: "pharmacokinetics",
  pp: "physiopathology", px: "psychology", rh: "rehabilitation",
  rt: "radiotherapy", su: "surgery", th: "therapy", to: "toxicity",
  tu: "therapeutic use", ur: "urine", ve: "veterinary", vi: "virology",
  ah: "anatomy and histology", cf: "cerebrospinal fluid", cl: "classification",
  cn: "congenital", cy: "cytology", eh: "ethnology", em: "embryology",
  es: "ethics", gd: "growth and development", in: "injuries",
  ip: "isolation and purification", ir: "innervation", lj: "legislation and jurisprudence",
  og: "organization and administration", po: "poisoning", ps: "parasitology",
  re: "radiation effects", sd: "supply and distribution",
  sn: "statistics and numerical data", st: "standards", td: "trends",
  tm: "transmission", tr: "transplantation",
  aa: "analogs and derivatives", bi: "biosynthesis", bs: "blood supply",
  ch: "chemistry", cs: "chemical synthesis", is: "instrumentation",
  sc: "secondary", ul: "ultrastructure"});
// Retired subheadings, searched as what PubMed itself rewrites their names to.
export const RENAMED = table({ ra: "diagnostic imaging", ri: "diagnostic imaging", us: "diagnostic imaging",
  se: "metabolism", ut: "statistics and numerical data" });
Object.assign(SUBHEADINGS, RENAMED);
export const RETIRED = table({ du: "diagnostic use" }); // no current subheading takes its place
// Ovid lists these as subject headings; in PubMed they are publication types and "X"[mh] finds nothing.
export const PUBLICATION_TYPES = new Set(["biography", "case reports", "clinical trial", "clinical trial, phase i", "clinical trial, phase ii", "clinical trial, phase iii", "clinical trial, phase iv", "comment", "comparative study", "controlled clinical trial", "editorial", "equivalence trial", "evaluation study", "guideline", "historical article", "interview", "letter", "meta-analysis", "multicenter study", "news", "observational study", "practice guideline", "pragmatic clinical trial", "published erratum", "randomized controlled trial", "retracted publication", "review", "systematic review", "validation study"]);
export const CHECK_TAGS = table({ animal: "Animals", human: "Humans" });
const has = (t, k) => k in t;

export class Untranslatable extends Error {
  constructor(message) { super(message); this.name = "Untranslatable"; }
}

export class Note {
  constructor(line, effect, text, dropped = false) {
    this.line = line; this.effect = effect; this.text = text; this.dropped = dropped;
  }
  key() { return JSON.stringify([this.line, this.effect, this.text, this.dropped]); }
}

// ---- small Python-set helpers (fields are Sets of strings) ---------------------------------
const subset = (a, b) => [...a].every((x) => b.has(x));
const meets = (a, ...b) => b.some((x) => a.has(x));
// Ovid date field -> the PubMed dates it may be (docs/date-fields-protocol.md).
const DATE_TAGS = { yr: ["dp"], dp: ["dp"], ep: ["epdat"], dt: ["crdt", "edat"], dc: ["crdt", "edat"],
  ez: ["crdt", "edat"], ed: ["edat", "dcom"] };
const lastDay = (year, month) => (month === 2 ? (year % 4 === 0 && (year % 100 !== 0 || year % 400 === 0) ? 29 : 28)
  : [4, 6, 9, 11].includes(month) ? 30 : 31);
const setEq = (a, b) => a.size === b.size && subset(a, b);

export function clean(text) { return pyStrip(text.replace(/[\[\]"]/g, " ")); }

// Python: sum(map(len, parts)) > MAX_QUERY, counting code points.
function tooLong(parts) {
  let total = 0;
  for (const p of parts) total += p.length;
  if (total <= MAX_QUERY) return false;
  total = 0;
  for (const p of parts) total += cpLen(p);
  return total > MAX_QUERY;
}

function join(op, parts) {
  if (parts.length === 1) return parts[0];
  // Lines that repeat earlier lines can double the query at every step.
  if (tooLong(parts)) throw new Untranslatable("the query would be too long: lines repeat one another");
  return "(" + parts.join(` ${op} `) + ")";
}

function product(lists) {
  let out = [[]];
  for (const list of lists) {
    const next = [];
    for (const prefix of out) for (const item of list) next.push([...prefix, item]);
    out = next;
  }
  return out;
}

function lookup(table_, key) {
  if (!table_) return undefined;
  if (table_ instanceof Map) return table_.get(key);
  return Object.prototype.hasOwnProperty.call(table_, key) ? table_[key] : undefined;
}

const YEARS = new RegExp(`^(${DIG}{4})(?:${SP}*[-:]${SP}*(${DIG}{4}))?$`, "u");
const SHORT_STEM_WORD = /^[^*$?#]+[*$]?$/u;
const PLAIN_WORD = /^[A-Za-z0-9\-']+$/;

export class Compiler {
  constructor(lines, headings = null, classes = null) {
    this.lines = new Map(lines.map((l) => [l.number, l]));
    this.headings = headings || {}; // lower-case name: MeSH heading to search
    this.classes = classes || {};   // lower-case name: narrower drug-action headings
    this.notes = new Map();         // insertion-ordered set of Notes, keyed by value
    this.variants = new Set();      // spellings we generated; PubMed need not know them
    this._cache = new Map();
    this._widening = 0;             // inside a part that may safely be left out
    this.compact = false;           // widen truncated spellings: the query would be too large
  }

  note(line, effect, text, dropped = false) {
    const n = new Note(line, effect, text, dropped);
    const k = n.key();
    if (!this.notes.has(k)) this.notes.set(k, n);
  }
  noteList() { return [...this.notes.values()]; }

  /** PubMed text for a line number or a node. Fails if nothing remains. */
  query(node = null, line = null, wanted = true) {
    if (node === null) {
      line = line || Math.max(...this.lines.keys());
      node = new ovid.Ref(line);
    }
    let result = this.compile(node, wanted, line || 0);
    if (!this.compact && Compiler._tooLarge(result)) {
      this.compact = true;
      this.notes = new Map(); this.variants = new Set(); this._cache = new Map();
      result = this.compile(node, wanted, line || 0);
    }
    if (Compiler._tooLarge(result)) result = shorter(result); // same meaning, fewer wildcards
    if (Compiler._tooLarge(result)) {
      const stars = result.split("*").length - 1;
      throw new Untranslatable(`line ${line}: more truncated words than PubMed can search: it needs ${stars} ` +
        `wildcards (*) and PubMed allows ${MAX_TRUNCATED}. To run it, split one long OR group ` +
        "into two searches and merge their records");
    }
    if (result === ALL || result === NONE) {
      throw new Untranslatable(`line ${line}: nothing in it can be expressed in PubMed`);
    }
    return result;
  }

  static _tooLarge(result) {
    if (typeof result !== "string") return false;
    let n = 0;
    for (let i = 0; i < result.length; i++) if (result.charCodeAt(i) === 42) n++;
    return n > MAX_TRUNCATED;
  }

  /**
   * What "keep not drop" really excludes when keep is one of drop's own conditions.
   * "54 not 55", where 55 is "limit 54 to english language", is "54 not english": the same records.
   * Excluding all of 55 instead meant translating line 54 again as an exclusion, far narrower than
   * the line kept, and most of what should go stayed in.
   */
  beyond(keep, drop) {
    if (!(keep instanceof ovid.Ref)) return drop;
    const others = [], seen = new Set(), waiting = [drop];
    let found = false;
    while (waiting.length) {
      const node = waiting.shift();
      if (node instanceof ovid.Ref) {
        if (node.line === keep.line) {
          found = true;
          continue;
        }
        const target = this.lines.get(node.line);
        if (!target.error && !seen.has(node.line) && target.node instanceof ovid.Bool && target.node.op === "and") {
          seen.add(node.line);
          waiting.unshift(...target.node.parts);
          continue;
        }
      } else if (node instanceof ovid.Bool && node.op === "and") {
        waiting.unshift(...node.parts);
        continue;
      }
      others.push(node);
    }
    if (!(found && others.length)) return drop;
    return others.length === 1 ? others[0] : new ovid.Bool("and", others);
  }

  compile(node, wanted, line) {
    if (node instanceof ovid.Ref) {
      const key = `${node.line}|${wanted}`;
      if (!this._cache.has(key)) {
        const target = this.lines.get(node.line);
        if (target.error) throw new Untranslatable(`line ${node.line}: ${target.error}`);
        this._cache.set(key, this.compile(target.node, wanted, node.line));
      }
      return this._cache.get(key);
    }
    if (node instanceof ovid.Bool) {
      const parts = node.parts.map((p) => this.compile(p, wanted, line));
      return this.boolean(node.op, parts, line);
    }
    if (node instanceof ovid.Not) {
      const keep = this.compile(node.keep, wanted, line);
      const drop = this.compile(this.beyond(node.keep, node.drop), !wanted, line);
      if (drop === NONE) {
        this.note(line, "may add records", "nothing is excluded on this line: the " +
          "exclusion could not be expressed in PubMed", true);
        return keep;
      }
      if (drop === ALL) return NONE;
      if (keep === NONE) return NONE;
      const kept = keep === ALL ? "all[sb]" : keep;
      if (tooLong([kept, drop])) throw new Untranslatable("the query would be too long: lines repeat one another");
      return `(${kept} NOT ${drop})`;
    }
    if (node instanceof ovid.Term) return this.term(node, wanted, line);
    if (node instanceof ovid.Heading) return this.heading(node, wanted, line);
    if (node instanceof ovid.Adj) return this.adjacent(node, wanted, line);
    if (node instanceof ovid.Dates) {
      if (node.field === "ed") return this.entryDate(node.start, node.end, wanted, line);
      if (!wanted) {
        // A wider publication date inside NOT would remove records Ovid keeps.
        this.note(line, "exclusion narrowed", "excluded publication-year limit left " +
          "out: PubMed's publication date may take in more than Ovid's year", true);
        return NONE;
      }
      return `("${node.start}"[dp] : "${node.end}"[dp])`;
    }
    if (node instanceof ovid.UnsupportedLimit) {
      const child = this.compile(node.child, wanted, line);
      const effect = wanted ? "may add records" : "exclusion narrowed";
      this.note(line, effect, `limit not translated: ${node.text}`, true);
      return wanted ? child : NONE;
    }
    throw new Untranslatable(`line ${line}: unknown node ${node && node.constructor ? node.constructor.name : typeof node}`);
  }

  /** Ovid .yr./.dp. with a year or a range of years; anything else is refused. */
  years(text, fields, wanted, line) {
    const found = YEARS.exec(pyStrip(text));
    if (!found) {
      throw new Untranslatable(
        `line ${line}: cannot read ${pyRepr(text)} as a year or a range such as 2015-2020`);
    }
    const first = found[1], last = found[2] || found[1];
    if (BigInt(digits(first)) > BigInt(digits(last))) {
      throw new Untranslatable(`line ${line}: the range ${first}-${last} runs backwards`);
    }
    if (!wanted) {
      this.note(line, "exclusion narrowed", "excluded publication-year line left out: " +
        "PubMed's publication date may take in more than Ovid's year", true);
      return NONE;
    }
    this.note(line, "may differ", "Ovid year searched as PubMed publication date [dp], " +
      "which also takes in electronic publication dates");
    return `("${first}/01/01"[dp] : "${last}/12/31"[dp])`;
  }

  /** A year, month or day searched in several date fields: every PubMed date they could be. */
  dateList(text, fields, wanted, line) {
    const found = /^([0-9]{4})([0-9]{2})?([0-9]{2})?([*$]?)$/.exec(text);
    const [, year, month, day, truncated] = found || [];
    if (!found || (month && !day && !truncated) || (month && !(Number(month) >= 1 && Number(month) <= 12)) ||
        (day && !(Number(day) >= 1 && Number(day) <= lastDay(Number(year), Number(month))))) {
      throw new Untranslatable(`line ${line}: cannot read ${pyRepr(text)} as a date in ` +
        `.${[...fields].sort(cmpCodePoints).join(",")}.`);
    }
    if (!wanted) {
      this.note(line, "exclusion narrowed", "excluded date line left out: PubMed's dates may take " +
        "in more than Ovid's", true);
      return NONE;
    }
    const start = `${year}/${month || "01"}/${day || "01"}`;
    const end = `${year}/${month || "12"}/${day || String(lastDay(Number(year), Number(month || 12))).padStart(2, "0")}`;
    const tags = [...new Set(Object.entries(DATE_TAGS).filter(([f]) => fields.has(f)).flatMap(([, several]) => several))];
    this.note(line, "may add records", "Ovid date fields searched as PubMed " + tags.map((t) => `[${t}]`).join(" OR "));
    return join("OR", tags.map((t) => `("${start}"[${t}] : "${end}"[${t}])`));
  }

  /** Ovid's entry date matched neither PubMed date alone, so use both safely. */
  entryDate(start, end, wanted, line) {
    const ranges = ["edat", "dcom"].map((tag) => `("${start}"[${tag}] : "${end}"[${tag}])`);
    if (wanted) {
      this.note(line, "may add records", "Ovid entry date searched as PubMed entry date OR completion date");
      return join("OR", ranges);
    }
    this.note(line, "exclusion narrowed", "excluded entry date required on both PubMed entry and completion date");
    return join("AND", ranges);
  }

  boolean(op, parts, line) {
    const [absorbing, neutral] = op === "or" ? [ALL, NONE] : [NONE, ALL];
    if (parts.some((p) => p === absorbing)) return absorbing;
    const kept = [...new Set(parts.filter((p) => p !== neutral))];
    if (!kept.length) return neutral;
    if (kept.length < parts.length && parts.some((p) => p === neutral)) {
      this.note(line, neutral === ALL ? "may add records" : "exclusion narrowed",
        `a part of this ${op.toUpperCase()} could not be expressed and was left out`, true);
    }
    return join(op.toUpperCase(), kept);
  }

  heading(node, wanted, line) {
    let tag = node.major ? "majr" : "mh";
    if (!node.explode) tag += ":noexp";
    let name = clean(node.name);
    if (!node.subheadings.length && PUBLICATION_TYPES.has(name.toLowerCase())) {
      this.note(line, "may differ", `${name}/ is a publication type in PubMed, searched as [pt]`);
      return node.explode ? `"${name}"[pt]` : `"${name}"[pt:noexp]`;
    }
    if (!node.subheadings.length && has(CHECK_TAGS, name.toLowerCase())) {
      this.note(line, "may differ", `${name}/ is the check tag ${CHECK_TAGS[name.toLowerCase()]} in PubMed`);
      name = CHECK_TAGS[name.toLowerCase()];
    }
    const found = wanted ? lookup(this.headings, name.toLowerCase()) : null;
    if (found) {
      this.note(line, "may add records", `${name}/ is not a heading PubMed recognises; searched as ${found}/`);
      name = found;
    }
    if (!node.subheadings.length) {
      if (wanted && node.explode && !node.major) {
        // Without drugs indexed by their action, translated drug-class headings lost records.
        const action = `"${name}"[pa]`;
        this.note(line, "may add records", `exp ${name}/ also searched as a pharmacological action [pa]`);
        const narrower = lookup(this.classes, name.toLowerCase()) || [];
        if (narrower.length) {
          this.note(line, "may add records",
            `exp ${name}/ also searched as its narrower pharmacological actions: ${narrower.join(", ")}`);
        }
        const actions = [action, ...narrower.map((n) => `"${clean(n)}"[pa]`)];
        return join("OR", [`"${name}"[${tag}]`, ...actions]);
      }
      return `"${name}"[${tag}]`;
    }
    const unknown = node.subheadings.filter((s) => !has(SUBHEADINGS, s) && !has(RETIRED, s));
    if (unknown.length) throw new Untranslatable(`line ${line}: unknown subheading code ${pyReprList(unknown)}`);
    const old = node.subheadings.filter((s) => has(RENAMED, s) || has(RETIRED, s));
    if (old.length && !wanted) {
      this.note(line, "exclusion narrowed", `excluded ${name}/ with a retired subheading left out`, true);
      return NONE;
    }
    if (old.some((s) => has(RETIRED, s))) {
      this.note(line, "may add records",
        `${name}/: 'diagnostic use' is retired, so the heading is searched with any subheading`);
      return `"${name}"[${tag}]`;
    }
    for (const code of old) {
      this.note(line, "may add records", `${name}/: retired subheading ${code} searched as ${RENAMED[code]}`);
    }
    if (!wanted && (tag === "mh" || tag === "majr")) {
      // PubMed would also take in narrower subheadings and so exclude too much.
      this.note(line, "exclusion narrowed", `excluded exp ${name}/ with a subheading: narrower headings kept`);
      tag += ":noexp";
    }
    const searched = [...new Set(node.subheadings.map((s) => SUBHEADINGS[s]))];
    return join("OR", searched.map((s) => `"${name}/${s}"[${tag}]`));
  }

  // ---- free text -------------------------------------------------------------------------

  term(node, wanted, line) {
    const fields = new Set(node.fields.length ? node.fields : ["mp"]);
    let text = clean(node.text);
    if (subset(fields, new Set(["pt"]))) {
      text = text.replace(/(?<=[\p{L}\p{N}_]{4})\$$/u, "*");
      if (/[?#$]|\*(?!$)/.test(text)) {
        throw new Untranslatable(`line ${line}: ${pyRepr(text)}: wildcard not understood in .pt.`);
      }
    }
    if (subset(fields, new Set(["sh", "fs", "xs"]))) {
      const codes = subset(fields, new Set(["fs", "xs"])) && text.includes(",");
      if (/[*$?#]/.test(text) || codes) {
        throw new Untranslatable(
          `line ${line}: ${pyRepr(text)}: a wildcard or a list is not understood in ` +
          `.${[...fields].sort(cmpCodePoints).join("/")}.`);
      }
    }
    if (subset(fields, new Set(["pt"]))) {
      // Ovid's .pt. is the exact type (measured 3 December 2026, reports/pt-exact.json).
      return `"${text}"[pt:noexp]`;
    }
    if (subset(fields, new Set(["sh"]))) {
      if (wanted && text.toLowerCase() === "humans") {
        this.note(line, "may differ", "PubMed records not yet given MeSH headings " +
          "(recent ones) have no Humans heading, so this narrows them out");
      }
      return `"${text}"[mh:noexp]`;
    }
    if (subset(fields, new Set(["fs", "xs"]))) {
      if (fields.has("xs")) {
        this.note(line, "may differ", "exploded subheading searched with PubMed [sh], " +
          "which includes narrower subheadings");
      }
      const lower = text.toLowerCase();
      const name = has(SUBHEADINGS, lower) ? SUBHEADINGS[lower] : (cpLen(text) > 2 ? text : null);
      if (!name) throw new Untranslatable(`line ${line}: unknown subheading code ${pyRepr(text)}`);
      if (has(RENAMED, lower)) {
        if (!wanted) {
          this.note(line, "exclusion narrowed", `excluded retired subheading left out: ${text}`, true);
          return NONE;
        }
        this.note(line, "may add records", `retired subheading ${text} searched as ${name}`);
      }
      if (fields.has("xs")) return `"${name}"[sh]`;
      if (!wanted) return `"${name}"[sh:noexp]`;
      this.note(line, "may add records", "PubMed [sh] also includes narrower subheadings");
      return `"${name}"[sh]`;
    }
    if (subset(fields, new Set(["rn"]))) return this.substance(text, wanted, line);
    if (subset(fields, new Set(["au"]))) return this.author(text, wanted, line);
    if (!wanted && subset(fields, new Set(Object.keys(DATE_TAGS))) && /^[12][*$]$/.test(text)) {
      // "not (1$ or 2$).ed." keeps records with no date yet; without it more are kept.
      this.note(line, "exclusion narrowed", "excluded 'has any date' line left out", true);
      return NONE;
    }
    if (subset(fields, new Set(Object.keys(DATE_TAGS))) && !(setEq(fields, new Set(["ed"])) ||
        (subset(fields, new Set(["yr", "dp"])) && !/[*$]$/.test(text)))) {
      return this.dateList(text, fields, wanted, line);
    }
    if (subset(fields, new Set(["ed"]))) {
      const year = /^(\p{Nd}{4})[*$]?$/u.exec(text);
      if (!year) throw new Untranslatable(`line ${line}: cannot read entry date ${pyRepr(text)}`);
      return this.entryDate(`${year[1]}/01/01`, `${year[1]}/12/31`, wanted, line);
    }
    if (subset(fields, new Set(["la"]))) {
      this.note(line, "may differ", "Ovid English-language limit searched as PubMed [la]");
      return "english[la]";
    }
    if (subset(fields, new Set(["yr", "dp"]))) return this.years(text, fields, wanted, line);
    if (meets(fields, "pt", "sh", "fs", "xs", "rn", "au", "la", ...Object.keys(DATE_TAGS))) {
      throw new Untranslatable(`line ${line}: unsupported field mix ${pyReprList([...fields].sort(cmpCodePoints))}`);
    }
    if (fields.has("ti") && subset(fields, new Set(["ti", "kw", "kf"])) && !setEq(fields, new Set(["ti"]))) {
      // Title plus keywords: search each, never widen to the abstract.
      const parts = ["ti", "kf"].map((f) => this.term(new ovid.Term(node.text, [f]), wanted, line));
      return this.boolean("or", parts, line);
    }
    if (meets(fields, "kw", "kf") && meets(fields, "ab", "tw") &&
        subset(fields, new Set(["ti", "ab", "tw", "kw", "kf"]))) {
      // [tiab] does not search keywords: search the text fields and the keywords apart.
      const textFields = [...fields].filter((f) => f !== "kw" && f !== "kf").sort(cmpCodePoints);
      const parts = [this.term(new ovid.Term(node.text, textFields), wanted, line),
        this.term(new ovid.Term(node.text, ["kf"]), wanted, line)];
      return this.boolean("or", parts, line);
    }
    const tag = this.tag(fields, wanted, line);
    if (tag === null) return NONE;
    // PubMed reads a bracket outside quotes as query grouping: one such word silently
    // emptied most of a long OR.
    let words = splitWS(text.replace(/[(){}]/g, " "));
    words = words.map((w) => w.replace(/:(\p{Nd}*)$/u, "*$1")); // Ovid ':' truncates
    if (!words.length) return this.giveUp(text, line, false, wanted ? ALL : NONE, "no searchable word");
    text = words.join(" ");
    if (words.length === 1) return this.word(words[0], tag, wanted, line);
    const hasWildcard = /[*$?#]/.test(text);
    if (!wanted) {
      if (/[?#]/.test(text) || !Compiler._stemsOk(words)) {
        this.note(line, "exclusion narrowed", `excluded phrase left out: ${text}`, true);
        return NONE;
      }
      this.note(line, "exclusion narrowed", `excluded phrase searched exactly: ${text}`);
      return `"${text.replaceAll("$", "*")}"[${tag}]`;
    }
    if (Compiler.shortStem(words)) {
      // Dropping the stem searched "brain dea*" as "brain": hundreds of times too wide.
      const phrase = text.replaceAll("$", "*");
      this.note(line, "may lose records",
        `${text}: searched as PubMed's exact phrase, because it cannot truncate ` +
        `${MIN_STEM - 1} letters on their own`);
      return `"${phrase}"[${tag}]`;
    }
    if (!hasWildcard && (tag === "ti" || tag === "tiab")) {
      this.note(line, "may add records", `phrase searched as adjacent words, any order: ${text}`);
      return `"${text}"[${tag}:~0]`;
    }
    this.note(line, "may add records", `phrase searched as separate words joined by AND: ${text}`);
    if (words.slice(1).some((w) => w.toLowerCase() === "a")) {
      this.note(line, "may add records", `${text}: the letter 'a' is left out, because ` +
        "PubMed does not search it on its own", true);
    }
    const parts = words.filter((w) => !STOPWORDS.has(w.toLowerCase()))
      .map((w) => this.word(w, tag, true, line, true));
    return this.boolean("and", parts.length ? parts : [ALL], line);
  }

  tag(fields, wanted, line) {
    if (setEq(fields, new Set(["ti"]))) return "ti";
    if (!wanted) {
      // Every other PubMed field is at least as wide as the Ovid one, so excluding on it
      // could remove records the original keeps.
      this.note(line, "exclusion narrowed", "excluded term in a wider PubMed field left out", true);
      return null;
    }
    if (meets(fields, "mp", "af")) {
      this.note(line, "may differ", "Ovid .mp./.af. searched in PubMed [all], which is wider: it also covers author, affiliation and journal fields");
      return "all";
    }
    if (meets(fields, "ot", "hw", "nm")) {
      this.note(line, "may differ", "Ovid original title, heading word and substance " +
        "name fields searched in PubMed [all], which is much wider: every field is searched, " +
        "including author, affiliation and journal");
      return "all";
    }
    if (subset(fields, new Set(["kw", "kf"]))) {
      this.note(line, "may differ", "Ovid keyword fields searched in PubMed [ot]");
      return "ot";
    }
    if (fields.has("tw")) {
      this.note(line, "may differ", "Ovid .tw. also searches heading words and substance names, " +
        "which PubMed [tiab] does not: this line may lose records");
    } else {
      this.note(line, "may add records", "title/abstract fields searched in PubMed [tiab] (which does not search keywords)");
    }
    return "tiab";
  }

  /** Ovid .au.: a person or a group named as author. */
  author(text, wanted, line) {
    if (!wanted) {
      this.note(line, "exclusion narrowed", `excluded .au. term left out: ${text}`, true);
      return NONE;
    }
    if (/[*$?#]/.test(text)) throw new Untranslatable(`line ${line}: ${pyRepr(text)}: wildcard in an .au. term`);
    this.note(line, "may differ", `${text}.au. searched as author and corporate author`);
    return join("OR", ["au", "cn"].map((tag) => `"${text}"[${tag}]`));
  }

  /** Ovid .rn.: a registry number or a substance name. */
  substance(text, wanted, line) {
    if (!wanted) {
      this.note(line, "exclusion narrowed", `excluded .rn. term left out: ${text}`, true);
      return NONE;
    }
    if (/[*$?#]/.test(text)) throw new Untranslatable(`line ${line}: ${pyRepr(text)}: wildcard in a .rn. term`);
    this.note(line, "may differ", `${text}.rn. searched as registry number, substance name or subject heading`);
    return join("OR", ["rn", "nm", "mh:noexp"].map((tag) => `"${text}"[${tag}]`));
  }

  /** A phrase with plain end truncation, its shortest stem three letters long. */
  static shortStem(words) {
    if (!words.every((w) => SHORT_STEM_WORD.test(w) && !UNREADABLE.test(w))) return false;
    const stems = words.filter((w) => w.endsWith("*") || w.endsWith("$")).map((w) => cpLen(w) - 1);
    return stems.length > 0 && Math.min(...stems) === MIN_STEM - 1;
  }

  static _stemsOk(words) {
    return words.filter((w) => /[*$]/.test(w))
      .every((w) => cpLen(stripChars(w, "*$0123456789", false, true)) >= MIN_STEM);
  }

  /** One word, possibly with Ovid wildcards. soft: failure may be dropped. */
  word(word, tag, wanted, line, soft = false) {
    const failed = wanted ? ALL : NONE;
    if (UNREADABLE.test(word)) return this.giveUp(word, line, soft, failed, "symbol not understood");
    if (word.includes("?") || word.includes("#")) return this.wildcard(word, tag, wanted, line, soft);
    const match = /^(.*?)[*$](\p{Nd}*)$/u.exec(word);
    if (!match) {
      const inner = /^([A-Za-z0-9]{2,})[*$]([A-Za-z0-9]{2,})$/.exec(word);
      if (inner && wanted) {
        const [, head, tail] = inner;
        this.note(line, "may differ",
          `${word}: wildcard inside a word searched as ${head}${tail}, or ${head} and ${tail}`);
        this.variants.add((head + tail).toLowerCase());
        return `(${head}${tail}[${tag}] OR (${head}[${tag}] AND ${tail}[${tag}]))`;
      }
      if (/[*$]/.test(word)) return this.giveUp(word, line, soft, failed, "wildcard inside a word");
      return `${word}[${tag}]`;
    }
    let [, stem, limit] = match;
    if (stem.slice(0, 1) === "*" || stem.slice(0, 1) === "$") { // Ovid has no left truncation
      this.note(line, "may differ", `${word}: wildcard before the word ignored`);
      stem = stripChars(stem, "*$", true, false);
      word = stripChars(word, "*$", true, false);
    }
    if (cpLen(stem) === MIN_STEM - 1 && isAlnum(stem) && wanted && !soft && !this._widening) {
      // Otherwise the search would be refused. Other endings are lost, and said so.
      const forms = [stem, stem + "s", stem + "es"];
      for (const f of forms) this.variants.add(f.toLowerCase());
      this.note(line, "may lose records",
        `${word}: PubMed needs ${MIN_STEM} letters before '*', so only ${forms.join(", ")} are searched`);
      return join("OR", forms.map((f) => `${f}[${tag}]`));
    }
    if (cpLen(stem) < MIN_STEM) {
      return this.giveUp(word, line, soft, failed, `fewer than ${MIN_STEM} letters before the wildcard`);
    }
    if (/[*$]/.test(stem)) return this.giveUp(word, line, soft, failed, "wildcard inside a word");
    if (limit) {
      if (!wanted) {
        this.note(line, "exclusion narrowed", `excluded limited truncation left out: ${word}`, true);
        return NONE;
      }
      this.note(line, "may add records", `limited truncation widened: ${word}`);
    }
    return `${stem}*[${tag}]`;
  }

  giveUp(word, line, soft, failed, reason) {
    if (soft || failed === NONE) {
      const effect = failed === ALL ? "may add records" : "exclusion narrowed";
      this.note(line, effect, `${word} left out: ${reason}`, true);
      return failed;
    }
    throw new Untranslatable(`line ${line}: ${pyRepr(word)}: ${reason}`);
  }

  /** Ovid '?' (zero or one character) and '#' (exactly one). */
  wildcard(word, tag, wanted, line, soft) {
    const failed = wanted ? ALL : NONE;
    if (!wanted) return this.giveUp(word, line, soft, NONE, "wildcard in an excluded term");
    const marks = [...word.matchAll(/[?#]/g)];
    const first = marks[0];
    const prefix = word.slice(0, first.index);
    const rest = stripChars(word.slice(first.index + 1), "*$", false, true);
    // With too short a stem to widen to, spelling out is the only way to say it; that needs
    // two real letters, and a digit's neighbours could be digits we do not spell.
    const letters = word.replace(/[?#*$]/g, "");
    const short = cpLen(prefix) < MIN_STEM && cpLen(letters) >= 2 && isAlpha(letters);
    if (this.compact && (word.endsWith("*") || word.endsWith("$")) && cpLen(prefix) >= MIN_STEM) {
      this.note(line, "may add records", `${word} widened to ${prefix}*: spelling it out ` +
        "would make the query too large for PubMed");
      return `${prefix}*[${tag}]`;
    }
    if (marks.length > 1 || cpLen(rest) >= 3 || short) {
      const variants = Compiler.spellings(word);
      if (variants) {
        this.note(line, "may differ", `${word} spelled out as ${variants.length} variants`);
        for (const v of variants) this.variants.add(v.toLowerCase());
        return join("OR", variants.map((v) => `${v}[${tag}]`));
      }
    }
    if (cpLen(prefix) >= MIN_STEM) {
      this.note(line, "may add records", `${word} widened to ${prefix}*`);
      return `${prefix}*[${tag}]`;
    }
    return this.giveUp(word, line, soft, failed, "wildcard cannot be expressed");
  }

  /** Every spelling of a word with '?' or '#', or null if that is not possible. */
  static spellings(word) {
    const core = stripChars(word, "*$", false, true);
    const truncated = core !== word;
    if (/[*$]/.test(core)) return null;
    const letters = "abcdefghijklmnopqrstuvwxyz".split("");
    const choices = new Map([["?", ["", "-", ...letters]], ["#", ["-", ...letters]]]);
    const pieces = core.split(/([?#])/).map((p) => choices.get(p) || [p]);
    let size = 1;
    for (const p of pieces) size *= p.length;
    if (size > MAX_VARIANTS) return null;
    let words = [...new Set(product(pieces).map((c) => c.join("")))];
    if (truncated) {
      if (Math.min(...words.map(cpLen)) < MIN_STEM) return null;
      words = words.map((w) => w + "*");
    }
    return words;
  }

  adjacent(node, wanted, line) {
    const choices = node.parts.map((p) => Compiler._plainWords(p));
    const fields = node.parts.map((p) => Compiler._fields(p));
    const plain = choices.every((c) => c && c.length) &&
      fields.every((f) => setEq(f, fields[0]));
    let tag = null;
    // Proximity searches title and abstract only, so no other field may be dropped.
    if (plain && fields[0].size && subset(fields[0], new Set(["ti", "ab", "tw", "kf", "kw"]))) {
      tag = setEq(fields[0], new Set(["ti"])) ? "ti" : meets(fields[0], "ab", "tw", "ti") ? "tiab" : null;
    }
    if (!wanted) {
      if (tag === "ti" && node.distance === 1) {
        const phrases = product(choices).map((c) => `"${c.join(" ")}"[ti]`);
        this.note(line, "exclusion narrowed", "excluded adjacency searched as exact phrase");
        return join("OR", phrases);
      }
      this.note(line, "exclusion narrowed", "excluded adjacency left out", true);
      return NONE;
    }
    let combos = 1;
    for (const choice of choices) combos *= choice && choice.length ? choice.length : 0;
    if (tag && combos > 0 && combos <= 25) {
      // Ovid allows the gap between each pair of words; PubMed counts them together.
      const gap = (node.distance - 1) * (choices.length - 1);
      this.note(line, "may add records", `adj${node.distance} searched as proximity ~${gap}`);
      const found = product(choices).map((c) => `"${c.join(" ")}"[${tag}:~${gap}]`);
      if (meets(fields[0], "kf", "kw")) {
        this.note(line, "may add records", "keywords have no proximity search: also searched with AND");
        found.push(join("AND", choices.map((choice) => join("OR", choice.map((w) => `${w}[ot]`)))));
      }
      return join("OR", found);
    }
    this.note(line, "may add records", `adj${node.distance} widened to AND`);
    const parts = [];
    for (const part of node.parts) {
      this._widening += 1;
      try {
        parts.push(this.compile(part, true, line));
      } catch (error) {
        if (!(error instanceof Untranslatable)) throw error;
        this.note(line, "may add records", `part of an adjacency left out (${error.message})`, true);
        parts.push(ALL);
      } finally {
        this._widening -= 1;
      }
    }
    return this.boolean("and", parts, line);
  }

  /** Single words without wildcards, or null. */
  static _plainWords(node) {
    const items = node instanceof ovid.Bool && node.op === "or" ? node.parts : [node];
    if (items.every((i) => i instanceof ovid.Term && PLAIN_WORD.test(i.text))) return items.map((i) => i.text);
    return null;
  }

  static _fields(node) {
    const items = node instanceof ovid.Bool ? node.parts : [node];
    const out = new Set();
    for (const i of items) for (const f of ovid.fieldsOf(i)) out.add(f);
    return out;
  }
}

// Python's int() of a year string made of decimal digits (any script).
function digits(s) { return String(Array.from(s).map((c) => ovidDigit(c)).join("")); }
function ovidDigit(c) {
  // Reuse pyInt through ovid-independent logic: decimal digits come in aligned runs of ten.
  let n = 0;
  const isNd = (cp) => cp >= 0 && /^\p{Nd}$/u.test(String.fromCodePoint(cp));
  const cp = c.codePointAt(0);
  while (isNd(cp - 1 - n)) n++;
  return n % 10;
}

/** Return [query, notes] for a list of strategy line strings (Python translate). */
export function translate(lines, final = null, headings = null, classes = null) {
  const compiler = new Compiler(ovid.parse(lines), headings, classes);
  const query = compiler.query(null, final);
  return [query, compiler.noteList()];
}
