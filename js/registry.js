// Port of allsearch/registry.py: the ClinicalTrials.gov API v2 client. It fails closed. Every
// request is `await transport(url)`, which returns the reply body as a string (a GET) and throws
// eutils.HttpError / eutils.NetworkError as the PubMed transport does. Also Once and ahead(),
// web.py's way of asking the registry once and while PubMed is being read.
import { HttpError, NetworkError } from "./eutils.js";
import { ValueError } from "./errors.js";
import { intOf } from "./pynum.js";
import { pyStr, quotePlus } from "./pyfmt.js";
import { cpSlice, isDecimal, pyRepr, pyStrip } from "./pystr.js";
import { utf8 } from "./bytes.js";

export const BASE = "https://clinicaltrials.gov/api/v2/";
export const SITE = "https://clinicaltrials.gov/study/";
export const FIELDS = ["NCTId", "BriefTitle", "OverallStatus", "StudyType", "DesignAllocation",
  "EnrollmentCount", "EnrollmentType", "PrimaryCompletionDate", "HasResults", "Reference"];
export const QUERIES = { condition: "query.cond", intervention: "query.intr", other: "query.term" };
const NCT = /^NCT\p{Nd}{8}$/u;
export const PAGE = 200;
export const LIMIT = 500; // trials taken from one search; more are reported, never silently dropped
export const MAX_BYTES = 20_000_000;
export const MAX_FIELD = 500;

export class RegistryError extends Error {
  constructor(message) { super(message); this.name = "RegistryError"; }
}

// ---- reading JSON the way Python's dict/list access fails ---------------------------------------
const isDict = (v) => v !== null && typeof v === "object" && !Array.isArray(v);
const has = (o, k) => Object.prototype.hasOwnProperty.call(o, k);
/** o[key]: a missing key, or something that is not a dict, is an error (Python's KeyError/TypeError). */
function idx(o, key) {
  if (!isDict(o)) throw new TypeError("not a dict");
  if (!has(o, key)) throw new Error(`KeyError: ${key}`);
  return o[key];
}
/** o.get(key, dflt) */
function dget(o, key, dflt) {
  if (!isDict(o)) throw new TypeError("not a dict");
  return has(o, key) ? o[key] : dflt;
}
/** What `for x in value` visits for a JSON value. */
function iterate(v) {
  if (Array.isArray(v)) return v;
  if (typeof v === "string") return Array.from(v);
  if (isDict(v)) return Object.keys(v);
  throw new TypeError("not iterable");
}
/** Python truthiness of a JSON value. */
const truthy = (v) => !(v === null || v === undefined || v === false || v === 0 || v === "" ||
  (Array.isArray(v) && !v.length) || (isDict(v) && !Object.keys(v).length));

const utf8Size = (s) => (s.length * 3 <= MAX_BYTES ? 0 : utf8(s).length);

/** A trial reduced to the fields used; RegistryError for a malformed number or unreadable results flag. */
export function trialOf(study) {
  const protocol = idx(study, "protocolSection");
  const identity = idx(protocol, "identificationModule");
  const nct = idx(identity, "nctId");
  if (typeof nct !== "string") throw new TypeError("expected string");
  if (!NCT.test(nct)) throw new RegistryError(`ClinicalTrials.gov sent a malformed trial number: ${pyRepr(nct)}`);
  const hasResults = idx(study, "hasResults");
  if (typeof hasResults !== "boolean") throw new RegistryError(`${nct}: whether results are posted is not readable`);
  const design = dget(protocol, "designModule", {});
  const status = dget(protocol, "statusModule", {});
  const enrolment = dget(design, "enrollmentInfo", {});
  const references = [];
  for (const r of iterate(dget(dget(protocol, "referencesModule", {}), "references", []))) {
    if (!isDict(r)) throw new TypeError("no attribute get");
    if (isDecimal(pyStr(dget(r, "pmid", "")))) references.push([pyStr(r.pmid), pyStr(dget(r, "type", ""))]);
  }
  return {
    nct, title: pyStr(dget(identity, "briefTitle", "")),
    status: pyStr(dget(status, "overallStatus", "")),
    completion: pyStr(dget(dget(status, "primaryCompletionDateStruct", {}), "date", "")),
    type: pyStr(dget(design, "studyType", "")),
    allocation: pyStr(dget(dget(design, "designInfo", {}), "allocation", "")),
    enrolment: dget(enrolment, "count", null),
    enrolment_type: pyStr(dget(enrolment, "type", "")),
    has_results: hasResults, references,
  };
}

const defaultSleep = (seconds) => new Promise((resolve) => setTimeout(resolve, seconds * 1000));
const urlencode = (params) => Object.entries(params).map(([k, v]) => `${quotePlus(String(k))}=${quotePlus(String(v))}`).join("&");

export class Registry {
  constructor({ transport, delay = 0.5, retries = 3, sleep = defaultSleep } = {}) {
    if (typeof transport !== "function") throw new RegistryError("no transport was given to the registry client");
    this.transport = transport; this.delay = delay; this.retries = retries; this.sleep = sleep;
    this.used = 0;
  }

  async _get(path, params = null) {
    const url = BASE + path + (params && Object.keys(params).length ? "?" + urlencode(params) : "");
    let problem = "";
    for (let attempt = 0; attempt < this.retries; attempt++) {
      this.used += 1;
      await this.sleep(this.delay);
      let body;
      try {
        body = await this.transport(url);
      } catch (error) {
        if (error instanceof HttpError) {
          if (error.status !== 429 && error.status < 500) {
            throw new RegistryError(`ClinicalTrials.gov refused the search (HTTP ${error.status}); check ` +
              "brackets and AND/OR in the registry fields");
          }
          problem = `HTTP ${error.status}`;
        } else if (error instanceof NetworkError) {
          if (error.cancelled) throw new RegistryError("cancelled");   // a Cancel is never retried
          problem = `${error.errorName}: ${error.message}`;
        } else throw error;
        await this.sleep(2 ** attempt);
        continue;
      }
      if (typeof body !== "string") throw new RegistryError("the transport did not return text");
      if (utf8Size(body) > MAX_BYTES) throw new RegistryError("the registry reply was larger than the size limit");
      let data;
      try { data = JSON.parse(body); } catch { throw new RegistryError("the registry reply was not readable data"); }
      if (!isDict(data)) throw new RegistryError("the registry reply had an unexpected shape");
      return data;
    }
    throw new RegistryError(`ClinicalTrials.gov unavailable after ${this.retries} attempts: ${problem}`);
  }

  /** {sent, data_timestamp, total, trials}. terms: {condition, intervention, other, limit}. */
  async search({ condition = "", intervention = "", other = "", limit = LIMIT } = {}) {
    const sent = {};
    for (const [k, v] of [["condition", condition], ["intervention", intervention], ["other", other]]) {
      const text = pyStrip(v);
      if (text) sent[QUERIES[k]] = cpSlice(text, 0, MAX_FIELD);
    }
    if (!Object.keys(sent).length) throw new ValueError("give the registry a condition, an intervention or other words");
    const timestamp = pyStr(dget(await this._get("version"), "dataTimestamp", ""));
    if (!timestamp) throw new RegistryError("the registry did not say how current its data are");
    let params = { ...sent, fields: FIELDS.join("|"), pageSize: Math.min(PAGE, limit), countTotal: "true" };
    const trials = new Map(), tokens = new Set();
    let total = null;
    while (trials.size < limit) {
      const data = await this._get("studies", params);
      try {
        if (total === null) total = intOf(idx(data, "totalCount"));
        for (const study of iterate(idx(data, "studies"))) {
          const trial = trialOf(study);
          if (trials.size < limit) trials.set(trial.nct, trial);
        }
      } catch (error) {
        if (error instanceof RegistryError || error?.name === "OverflowError") throw error;
        throw new RegistryError("the registry reply did not have the expected fields");
      }
      const token = has(data, "nextPageToken") ? data.nextPageToken : null;
      if (!truthy(token) || !truthy(data.studies)) break;
      if (typeof token === "object") {
        const unhashable = new TypeError(`unhashable type: '${Array.isArray(token) ? "list" : "dict"}'`);
        throw unhashable;
      }
      const key = typeof token === "string" ? `s:${token}` : `n:${Number(token)}`;
      if (tokens.has(key)) throw new RegistryError("the registry repeated a page of results");
      tokens.add(key);
      params = { ...params, pageToken: pyStr(token) };
    }
    if (total === null) throw new TypeError("'<' not supported between instances of 'int' and 'NoneType'");
    if (trials.size < Math.min(total, limit)) {
      throw new RegistryError(`the registry reported ${total} trials but sent only ${trials.size}`);
    }
    return { sent, data_timestamp: timestamp, total, trials: [...trials.values()] };
  }
}

/**
 * A registry client that sends one search once and keeps the answer or the failure (web.Once).
 * `kept` holds [found, error] for every search that has finished.
 */
export class Once {
  constructor(client) { this.client = client; this.pending = new Map(); this.kept = new Map(); }

  async search(terms) {
    const name = JSON.stringify(Object.entries(terms).sort((a, b) => (a[0] < b[0] ? -1 : a[0] > b[0] ? 1 : 0)));
    if (!this.pending.has(name)) {
      const run = (async () => {
        try {
          const found = await this.client.search(terms);
          this.kept.set(name, [found, null]);
        } catch (error) {
          if (!(error instanceof RegistryError || error instanceof ValueError)) {
            this.pending.delete(name); // anything else is not kept: asking again asks again
            throw error;
          }
          this.kept.set(name, [null, error]);
        }
        return this.kept.get(name);
      })();
      this.pending.set(name, run);
    }
    const [found, error] = await this.pending.get(name);
    if (error) throw error;
    return found;
  }

  /** The first search that found something, or null (the receipt's ClinicalTrials.gov part). */
  firstFound() {
    for (const [found] of this.kept.values()) if (found) return found;
    return null;
  }
}

/**
 * Starts the search now, so the registry is asked while PubMed is read (web.Ahead). The answer
 * or the failure is kept by `once`; whoever asks for it later gets it (or the error).
 */
export function ahead(once, terms) {
  once.search(terms).catch(() => {});
}
