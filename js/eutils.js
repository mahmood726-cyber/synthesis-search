// Port of allsearch/eutils.py (the part the browser app needs): a small PubMed E-utilities
// client that fails closed and stays within a request budget. Every request is
// `await transport(endpoint, params)`, which returns the reply body as a string.
// Not ported (the app does not use them): texts(), entry_date().
import { cmpCodePoints, cpSlice, pyStrip, stripChars, SP } from "./pystr.js";
import { pyStr } from "./pyfmt.js";
import * as xml from "./xml.js";

export const BASE = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/";
export const TOOL = "allsearch";
export const MAX_BYTES = 20_000_000;
export const PEAK_BUDGET = 100; // largest job NCBI accepts at any time of day

export class PubMedError extends Error {
  constructor(message) { super(message); this.name = "PubMedError"; }
}
export class BudgetExhausted extends PubMedError {
  constructor(message) { super(message); this.name = "BudgetExhausted"; }
}
/** What a transport throws for an HTTP error status (Python's urllib.error.HTTPError). */
export class HttpError extends Error {
  constructor(status, message = "") { super(message); this.name = "HTTPError"; this.status = status; }
}
/** What a transport throws when the network fails (Python's OSError, TimeoutError, ...). */
export class NetworkError extends Error {
  constructor(errorName, message = "") { super(message); this.name = "NetworkError"; this.errorName = errorName; }
}

const HOUR = 3_600_000;
// Day of month of the nth Sunday (1-based) of a month, in UTC.
function nthSunday(year, month0, nth) {
  const first = new Date(Date.UTC(year, month0, 1));
  const weekday = (first.getUTCDay() + 6) % 7; // Monday = 0
  return 1 + ((6 - weekday) % 7 + 7) % 7 + 7 * (nth - 1);
}

/** Is this Date a weekend, or 9 PM-5 AM, in US Eastern time? */
export function offPeak(now) {
  const t = now.getTime(), year = now.getUTCFullYear();
  const starts = Date.UTC(year, 2, nthSunday(year, 2, 2), 7);
  const ends = Date.UTC(year, 10, nthSunday(year, 10, 1), 6);
  const eastern = new Date(t - (starts <= t && t < ends ? 4 : 5) * HOUR);
  const weekday = (eastern.getUTCDay() + 6) % 7;
  return weekday >= 5 || eastern.getUTCHours() >= 21 || eastern.getUTCHours() < 5;
}

const utf8Length = (s) => (s.length * 3 <= MAX_BYTES ? 0 : new TextEncoder().encode(s).length);

/** json.loads(text, strict=False): raw control characters are allowed inside strings. */
export function loadsLoose(text) {
  let out = "", inString = false, escaped = false;
  for (let i = 0; i < text.length; i++) {
    const c = text[i], code = text.charCodeAt(i);
    if (inString) {
      if (escaped) escaped = false;
      else if (c === "\\") escaped = true;
      else if (c === '"') inString = false;
      else if (code < 0x20) { out += "\\u" + code.toString(16).padStart(4, "0"); continue; }
    } else if (c === '"') inString = true;
    out += c;
  }
  return JSON.parse(out);
}

const isObject = (v) => v !== null && typeof v === "object" && !Array.isArray(v);
const has = (o, k) => isObject(o) && Object.prototype.hasOwnProperty.call(o, k);
/** value[key] for a dict, as Python: KeyError (here Error) when absent. */
function need(o, key) {
  if (!isObject(o)) throw new TypeError("not a dict");
  if (!has(o, key)) throw new Error(`KeyError: ${key}`);
  return o[key];
}
/** list(x) */
function pyList(x) {
  if (Array.isArray(x)) return [...x];
  if (typeof x === "string") return Array.from(x);
  if (isObject(x)) return Object.keys(x);
  throw new TypeError("not iterable");
}
/** int(x) for a JSON value */
function pyInt(x) {
  if (typeof x === "number") { if (!Number.isFinite(x)) throw new Error("ValueError"); return Math.trunc(x); }
  if (typeof x === "boolean") return x ? 1 : 0;
  if (typeof x === "string") {
    const s = pyStrip(x);
    if (!/^[+-]?\d+(?:_\d+)*$/.test(s)) throw new Error("ValueError: invalid literal for int()");
    return Number(s.replace(/_/g, ""));
  }
  throw new TypeError("int() argument");
}
const bad = (e) => e instanceof PubMedError; // faults of ours are not turned into PubMedError

/** The default sleep: seconds. */
const defaultSleep = (seconds) => new Promise((resolve) => setTimeout(resolve, seconds * 1000));

export class PubMed {
  constructor({ budget = PEAK_BUDGET, delay = 0.4, retries = 3, transport, sleep = defaultSleep,
                clock = () => new Date(), polite = false } = {}) {
    if (typeof transport !== "function") throw new PubMedError("no transport was given to the PubMed client");
    this.budget = budget; this.delay = delay; this.retries = retries;
    this.transport = transport; this.sleep = sleep; this.clock = clock; this.polite = polite;
    this.used = 0;
    this.warnings = new Map(); // JSON of [kind, value]: [kind, value], in the order PubMed said them
    if (this.polite && budget > PEAK_BUDGET && !offPeak(clock())) {
      throw new PubMedError(`a job of more than ${PEAK_BUDGET} requests is for weekends or 9 PM-5 AM ` +
        "US Eastern time (NCBI policy); it is not off-peak now");
    }
  }

  /** The (kind, value) pairs PubMed said it ignored, in order. */
  warningList() { return [...this.warnings.values()]; }

  async _call(endpoint, params) {
    let problem = "";
    for (let attempt = 0; attempt < this.retries; attempt++) {
      if (this.used >= this.budget) throw new BudgetExhausted(`request budget of ${this.budget} used up`);
      if (this.polite && this.used >= PEAK_BUDGET && !offPeak(this.clock())) {
        throw new BudgetExhausted("off-peak hours ended during a large job");
      }
      this.used += 1;
      await this.sleep(this.delay);
      let body;
      try {
        body = await this.transport(endpoint, { db: "pubmed", ...params, tool: TOOL });
      } catch (error) {
        if (error instanceof HttpError) {
          if (error.status !== 429 && error.status < 500) throw new PubMedError(`PubMed returned HTTP ${error.status}`);
          problem = `HTTP ${error.status}`;
          // A Retry-After the server sent (whole seconds, at most 30) is waited out before the usual back-off.
          const asked = Number.isFinite(error.retryAfter) ? Math.min(Math.max(error.retryAfter, 0), 30) : 0;
          await this.sleep(Math.max(2 ** attempt, asked));
          continue;
        } else if (error instanceof NetworkError) {
          if (error.cancelled) throw new PubMedError("cancelled");   // a Cancel is never retried
          problem = `${error.errorName}: ${error.message}`;
        } else throw error;
        await this.sleep(2 ** attempt);
        continue;
      }
      if (typeof body !== "string") throw new PubMedError("the transport did not return text");
      if (utf8Length(body) > MAX_BYTES) throw new PubMedError("response larger than the size limit");
      return body;
    }
    throw new PubMedError(`PubMed unavailable after ${this.retries} attempts: ${problem}`);
  }

  /** [count, [pmid]]. Records any phrases PubMed says it ignored. */
  async search(term, retmax = 0) {
    let body;
    for (let attempt = 0; attempt < this.retries; attempt++) {
      body = await this._call("esearch.fcgi", { term, retmax, retmode: "json" });
      if (!body.includes("Search Backend failed") || attempt === this.retries - 1) break;
      await this.sleep(2 ** attempt); // a temporary fault sent inside a normal reply
    }
    let result, count, ids;
    try {
      result = need(loadsLoose(body), "esearchresult");
      if (has(result, "ERROR")) throw new PubMedError(`PubMed error: ${pyStr(result.ERROR)}`);
      count = pyInt(need(result, "count"));
      ids = pyList(need(result, "idlist"));
    } catch (error) {
      if (bad(error)) throw error;
      throw new PubMedError("PubMed reply was not the expected search result");
    }
    for (const group of ["errorlist", "warninglist"]) {
      const got = has(result, group) ? result[group] : null;
      if (!got || (Array.isArray(got) && !got.length)) continue; // (... or {}): empty is falsy in Python
      if (!isObject(got)) throw new TypeError("PubMed sent a message list that is not a dict");
      for (const [kind, values] of Object.entries(got)) {
        for (const value of pyList(values)) this.warnings.set(JSON.stringify([kind, value]), [kind, value]);
      }
    }
    return [count, ids];
  }

  /** Which build of PubMed answered, and when it was last updated. */
  async info() {
    const body = await this._call("einfo.fcgi", { retmode: "json" });
    try {
      let record = need(need(loadsLoose(body), "einforesult"), "dbinfo");
      record = Array.isArray(record) ? record[0] : record;
      if (record === undefined) throw new Error("IndexError");
      return { build: need(record, "dbbuild"), last_update: need(record, "lastupdate") };
    } catch (error) {
      if (bad(error)) throw error;
      throw new PubMedError("PubMed database information was not readable");
    }
  }

  /** Which of these PMIDs does the query retrieve? size PMIDs per request. Returns a Set. */
  async matching(query, pmids, size = 200) {
    pmids = [...pmids];
    if (!pmids.length) return new Set();
    const found = new Set();
    for (let start = 0; start < pmids.length; start += size) {
      const chunk = pmids.slice(start, start + size);
      const uids = chunk.map((p) => `${p}[uid]`).join(" OR ");
      const term = query === null ? `(${uids})` : `(${query}) AND (${uids})`;
      const [count, ids] = await this.search(term, chunk.length);
      const allowed = new Set(chunk);
      if (count !== ids.length || !ids.every((i) => allowed.has(i))) {
        throw new PubMedError("PubMed returned an inconsistent PMID check");
      }
      for (const i of ids) found.add(i);
    }
    return found;
  }

  /** The one MeSH heading that lists this name among its terms, or null. */
  async meshHeading(name) {
    const wanted = pyStrip(name).toLowerCase();
    const body = await this._call("esearch.fcgi", { db: "mesh", term: `"${wanted}"[MeSH Terms]`, retmax: 20, retmode: "json" });
    const [ids, complete] = PubMed._meshIds(body);
    if (!complete) return null; // too many to know that only one lists this name
    const matches = (await this._meshRecords(ids))
      .filter((r) => r.terms.some((t) => t.toLowerCase() === wanted)).map((r) => r.terms[0]);
    return matches.length === 1 ? matches[0] : null;
  }

  /** Map name -> [headings] for the names that have narrower drug-action headings. */
  async narrowerDrugClasses(names) {
    const wanted = [...new Set(Array.from(names, (n) => pyStrip(n).toLowerCase()))].sort(cmpCodePoints);
    const out = new Map();
    if (!wanted.length) return out;
    const body = await this._call("esearch.fcgi", {
      db: "mesh", retmax: 500, retmode: "json", term: wanted.map((n) => `"${n}"[MeSH Terms]`).join(" OR ")});
    const [ids, complete] = PubMed._meshIds(body);
    if (!complete) throw new PubMedError("too many MeSH records to list: narrower drug classes unknown");
    const records = await this._meshRecords(ids);
    for (const name of wanted) {
      const found = records.filter((r) => r.terms.some((t) => t.toLowerCase() === name));
      if (found.length !== 1) continue;
      const below = new Set(), seen = new Set();
      let level = found[0].drug_children;
      while (level.length) {
        for (const k of level) seen.add(k);
        const children = await this._meshRecords(level);
        for (const c of children) below.add(c.terms[0]);
        const next = new Set();
        for (const c of children) for (const k of c.drug_children) if (!seen.has(k)) next.add(k);
        level = [...next].sort(cmpCodePoints);
      }
      if (below.size) out.set(name, [...below].sort(cmpCodePoints));
    }
    return out;
  }

  /** [identifiers, whether that is all of them] from a MeSH search reply. */
  static _meshIds(body) {
    try {
      const result = need(loadsLoose(body), "esearchresult");
      const ids = pyList(need(result, "idlist"));
      return [ids, pyInt(has(result, "count") ? result.count : ids.length) <= ids.length];
    } catch (error) {
      if (bad(error)) throw error;
      throw new PubMedError("PubMed MeSH reply was not readable");
    }
  }

  /** The headings (not other kinds of MeSH record) among these ids. */
  async _meshRecords(ids) {
    if (!ids.length) return [];
    const body = await this._call("esummary.fcgi", { db: "mesh", id: ids.join(","), retmode: "json" });
    try {
      const result = need(loadsLoose(body), "result");
      const out = [];
      for (const uid of pyList(need(result, "uids"))) {
        const record = need(result, uid);
        if (need(record, "ds_recordtype") !== "descriptor") continue;
        const terms = pyList(need(record, "ds_meshterms"));
        if (!terms.length) throw new PubMedError("PubMed sent a MeSH heading without a name");
        const children = new Set();
        for (const link of has(record, "ds_idxlinks") ? pyList(record.ds_idxlinks) : []) {
          if (String(need(link, "treenum")).startsWith("D27.")) {
            for (const child of pyList(need(link, "children"))) children.add(pyStr(child));
          }
        }
        out.push({ terms, drug_children: [...children].sort(cmpCodePoints) });
      }
      return out;
    } catch (error) {
      if (bad(error)) throw error;
      throw new PubMedError("PubMed MeSH reply was not readable");
    }
  }

  /** {pmid: {title, year, mesh, ncts, registry_ids, dois}} for the records returned. */
  async describe(pmids, size = 200) {
    pmids = [...pmids];
    const out = {};
    for (let start = 0; start < pmids.length; start += size) {
      const body = await this._call("efetch.fcgi", { id: pmids.slice(start, start + size).join(","), retmode: "xml" });
      let root;
      try { root = xml.fromString(body); } catch (error) {
        if (error instanceof xml.XmlParseError) throw new PubMedError("PubMed record reply was not readable XML");
        throw error;
      }
      if (root.tag !== "PubmedArticleSet" || [...xml.descendants(root)].some((e) => e.tag === "ERROR")) {
        throw new PubMedError("PubMed sent an error instead of the records");
      }
      for (const article of xml.iter(root, "PubmedArticle")) {
        const pmid = xml.findtext(article, ["MedlineCitation", "PMID"]);
        const all = [...xml.descendants(article)];
        const title = all.find((e) => e.tag === "ArticleTitle") ?? null;
        let year = null;
        for (const pd of all.filter((e) => e.tag === "PubDate")) { const y = xml.findtext(pd, ["Year"]); if (y !== null) { year = y; break; } }
        let medline = null;
        for (const pd of all.filter((e) => e.tag === "PubDate")) { const y = xml.findtext(pd, ["MedlineDate"]); if (y !== null) { medline = y; break; } }
        year = year || cpSlice(medline || "", 0, 4);
        const mesh = [];
        for (const heading of all.filter((e) => e.tag === "MeshHeading")) {
          for (const d of heading.children) if (d.tag === "DescriptorName" && d.text) mesh.push(d.text);
        }
        const ncts = [];
        for (const bank of all.filter((e) => e.tag === "DataBank")) {
          if (xml.findtext(bank, ["DataBankName"]) !== "ClinicalTrials.gov") continue;
          for (const n of xml.iter(bank, "AccessionNumber")) if (n.text) ncts.push(pyStrip(n.text).toUpperCase());
        }
        // The record's own DOIs only: its reference list carries others.
        const dois = [];
        const path = (el, steps) => { let cur = [el]; for (const s of steps) cur = cur.flatMap((e) => e.children.filter((c) => c.tag === s)); return cur; };
        for (const e of path(article, ["PubmedData", "ArticleIdList", "ArticleId"])) if (e.attrs.get("IdType") === "doi") dois.push(e.text);
        for (const e of path(article, ["MedlineCitation", "Article", "ELocationID"])) if (e.attrs.get("EIdType") === "doi") dois.push(e.text);
        const carried = new Set();
        for (const bank of all.filter((e) => e.tag === "DataBank")) {
          for (const n of xml.descendants(bank)) if (n.tag === "AccessionNumber" && n.text) carried.add(pyStrip(n.text).toUpperCase());
        }
        const texts = (parent, tag) => all.filter((e) => e.tag === parent)
          .flatMap((e) => e.children.filter((c) => c.tag === tag))
          .map((e) => pyStrip(xml.textOf(e))).join(" ");
        out[pmid === null ? "None" : pmid] = {
          title: title ? pyStrip(xml.textOf(title)) : "",
          abstract: texts("Abstract", "AbstractText"), keywords: texts("KeywordList", "Keyword"),
          year: year || "", mesh, ncts: [...new Set(ncts)].sort(cmpCodePoints),
          registry_ids: [...carried].sort(cmpCodePoints),
          dois: [...new Set(dois.filter((d) => d).map((d) => pyStrip(d).toLowerCase()))].sort(cmpCodePoints),
        };
      }
    }
    return out;
  }

  /** Every one of these records in PubMed's MEDLINE text format (.nbib). */
  async medline(pmids, size = 200) {
    pmids = Array.from(pmids, String);
    const parts = [];
    const line = new RegExp(String.raw`(?:^|(?<=\n))PMID- (\p{Nd}+)${SP}*(?=\n|$)`, "gu");
    for (let start = 0; start < pmids.length; start += size) {
      const chunk = pmids.slice(start, start + size);
      const text = await this._call("efetch.fcgi", { id: chunk.join(","), rettype: "medline", retmode: "text" });
      const sent = [...text.matchAll(line)].map((m) => m[1]);
      const a = [...sent].sort(cmpCodePoints), b = [...chunk].sort(cmpCodePoints);
      if (a.length !== b.length || a.some((x, i) => x !== b[i])) {
        const have = new Set(sent);
        const missing = new Set(chunk.filter((p) => !have.has(p))).size;
        throw new PubMedError(`PubMed did not send exactly the records asked for ` +
          `(${missing} missing of ${chunk.length}); nothing was saved`);
      }
      parts.push(stripChars(text, "\r\n").replace(/\r\n/g, "\n"));
    }
    return parts.length ? parts.join("\n\n") + "\n" : "";
  }
}
