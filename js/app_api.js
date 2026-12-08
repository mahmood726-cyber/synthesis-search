// The small surface the browser app calls. Each function returns {status, html} (or, for a
// download, {status, kind: "file", name, text}). `html` is the body that goes inside the page
// shell (what web.py passes to page()); the shell, form and navigation belong to the app.
import { MAX_LINES, MAX_LINE_CHARS, MAX_PMIDS, MOST } from "./generated.js";
import * as eutils from "./eutils.js";
import * as exportMod from "./export.js";
import * as inputs from "./inputs.js";
import * as registry from "./registry.js";
import { StrategyError } from "./ovid.js";
import { Untranslatable } from "./pubmed.js";
import * as views from "./views.js";
import { today } from "./clock.js";
import { ValueError } from "./errors.js";
import { commas } from "./pyfmt.js";
import { pyStrip, stripChars } from "./pystr.js";

export { MOST };

// Python's (ValueError, PubMedError, OSError): what is explained to the person rather than a fault.
function isExpected(error) {
  return error instanceof ValueError || error instanceof StrategyError || error instanceof Untranslatable ||
    error instanceof eutils.PubMedError || error instanceof eutils.NetworkError || error?.constructor === Error;
}

// Python's f"Synthesis Search failed ({type(error).__name__}: {error})" for a fault of ours.
const fault = (error) => ({ status: 500, html: views.problem(`Synthesis Search failed (${error?.name ?? "Error"}: ${error?.message ?? error})`) });

function readStrategy(text) {
  let raw;
  try {
    raw = inputs.strategyLines(text);
  } catch (error) {
    if (!pyStrip(text)) {
      throw new ValueError("Paste your Ovid search lines in step 1 (the numbered " +
        "lines from a published review's appendix), or open Load " +
        "an example strategy.");
    }
    throw error;
  }
  if (raw.length > MAX_LINES) throw new ValueError(`a strategy can have at most ${MAX_LINES} lines here`);
  if (raw.some((line) => Array.from(line).length > MAX_LINE_CHARS)) {
    throw new ValueError(`a strategy line can have at most ${commas(MAX_LINE_CHARS)} characters here`);
  }
  return raw;
}

// web.REGISTRY_FIELDS, in its order (the edit form keeps the boxes in this order).
const REGISTRY_FIELDS = ["condition", "intervention", "other"];

// The three registry boxes as the Python form reads them: a missing box is empty, and only line
// breaks are trimmed from the ends (the registry search strips the rest).
function readTerms(terms) {
  const out = {};
  for (const name of REGISTRY_FIELDS) out[name] = stripChars(String(terms?.[name] ?? ""), "\r\n");
  return out;
}

function checked(text, raw, terms) {
  return views.countsNote(inputs.countsRemoved(text), inputs.notesRemoved(text), inputs.headersRemoved(text)) + views.translationView(raw) +
    views.registerPreview(terms);
}

/**
 * The translation page for what was typed: {status, html}. Nothing is sent anywhere. options.terms is
 * {other, condition, intervention}: the registry boxes, shown back as what the registry would be sent.
 */
export function translateView(text, options = {}) {
  try {
    return { status: 200, html: checked(text, readStrategy(text), readTerms(options.terms)) };
  } catch (error) {
    if (isExpected(error)) return { status: 200, html: views.problem(error.message) };
    return fault(error);
  }
}

/**
 * Run the search on PubMed: {status, html}. knownText is one PMID per line; options:
 * {counts: count the records of every line, terms: {other, condition, intervention}, registry: a client
 * from makeRegistry}. client comes from makeClient. With words in any of the three boxes (and a registry)
 * ClinicalTrials.gov is searched too and its trials are grouped by their linked PubMed papers.
 */
export async function runView(text, knownText, client, options = {}) {
  try {
    const raw = readStrategy(text);
    const studies = inputs.pmids(knownText ?? "", "Known studies");
    if (studies.length > MAX_PMIDS) throw new ValueError(`at most ${MAX_PMIDS} known studies can be given here`);
    const terms = readTerms(options.terms);
    if (!views.translation(raw)[raw.length - 1].query) return { status: 200, html: checked(text, raw, terms) };
    return { status: 200, html: await views.runView(raw, studies, client, { typed: text, lineCounts: Boolean(options.counts),
      note: options.note ?? "", terms, registry: options.registry ?? null }) };
  } catch (error) {
    if (isExpected(error)) return { status: 200, html: views.problem(error.message) };
    return fault(error);
  }
}

/**
 * The records of a search as a file: {status, kind: "file", name, text}, or {status, html}
 * when the strategy cannot be searched or the download fails. format is "nbib" or "pmids".
 */
export async function exportRecords(text, format, client) {
  try {
    const raw = readStrategy(text);
    if (!views.translation(raw)[raw.length - 1].query) return { status: 200, html: checked(text, raw, readTerms(null)) };
    const [body, count] = await exportMod.exportRecords(client, raw, format);
    return { status: 200, kind: "file", text: body,
             name: `synthesis-search-pubmed-${today()}-${count}-records.${exportMod.FORMATS[format]}` };
  } catch (error) {
    if (isExpected(error)) return { status: 200, html: views.problem(error.message) };
    return fault(error);
  }
}

/**
 * A fetch-based transport for makeClient: POSTs the parameters (form-encoded, as the Python
 * client does) and returns the body text. No User-Agent and no e-mail address are sent.
 */
/**
 * fetch with a timeout and an abort signal, for every request this page makes. The timer and the listener are always
 * released. A Cancel is flagged (`cancelled`) so the client does not retry it.
 */
async function guardedFetch(fetchImpl, url, init, { timeoutMs = 30000, getSignal = () => undefined } = {}) {
  const control = new AbortController();
  const outer = getSignal();
  const onAbort = () => control.abort();
  let timedOut = false;
  if (outer) { if (outer.aborted) control.abort(); else outer.addEventListener("abort", onAbort, { once: true }); }
  const timer = setTimeout(() => { timedOut = true; control.abort(); }, timeoutMs);
  const fail = (error) => {
    const aborted = error?.name === "AbortError";
    const failure = new eutils.NetworkError(error?.name ?? "Error", aborted ?
      (timedOut ? `no reply within ${Math.round(timeoutMs / 1000)} seconds` : "cancelled") : (error?.message ?? String(error)));
    if (aborted && !timedOut) failure.cancelled = true;
    return failure;
  };
  try {
    let response;
    try { response = await fetchImpl(url, { ...init, signal: control.signal }); } catch (error) { throw fail(error); }
    if (!response.ok) {
      const failure = new eutils.HttpError(response.status, response.statusText);
      const header = response.headers?.get?.("Retry-After");
      const asked = header == null || String(header).trim() === "" ? NaN : Number(header);
      if (Number.isFinite(asked) && asked >= 0) failure.retryAfter = asked;   // whole seconds only; a date is ignored
      throw failure;
    }
    try { return await response.text(); } catch (error) { throw fail(error); }
  } finally {
    clearTimeout(timer);
    if (outer) outer.removeEventListener("abort", onAbort);
  }
}

export function fetchTransport(fetchImpl = globalThis.fetch, getKey = () => "", guard = {}) {
  return async (endpoint, params) => {
    // An NCBI API key, if the user gave one, goes in the POST body (never the address) and only to NCBI.
    const key = getKey();
    const all = key ? { ...params, api_key: key } : params;
    return guardedFetch(fetchImpl, eutils.BASE + endpoint, {
      method: "POST", body: new URLSearchParams(Object.entries(all).map(([k, v]) => [k, String(v)])),
      headers: { "Content-Type": "application/x-www-form-urlencoded" },
    }, guard);
  };
}

/** NCBI allows 3 requests a second without a key and 10 with one: the pause between requests. */
export const DELAY_NO_KEY = 0.4, DELAY_WITH_KEY = 0.11;
/** True for something that looks like an NCBI API key (letters and digits only, a sensible length). */
export const validKey = (k) => /^[A-Za-z0-9]{20,64}$/.test(String(k ?? ""));

/** A PubMed client: transport(endpoint, params) -> body text. options: budget, delay, retries, sleep, clock, polite. */
export function makeClient(transport = fetchTransport(), options = {}) {
  return new eutils.PubMed({ ...options, transport });
}

/**
 * A fetch-based GET transport for makeRegistry: returns the body text. No User-Agent, no e-mail address
 * and no custom header are sent (ClinicalTrials.gov's API v2 answers browser requests).
 */
export function fetchGet(fetchImpl = globalThis.fetch, guard = {}) {
  return async (url) => guardedFetch(fetchImpl, url, {}, guard);
}

/** A ClinicalTrials.gov client: transport(url) -> body text. options: delay, retries, sleep. */
export function makeRegistry(transport = fetchGet(), options = {}) {
  return new registry.Registry({ ...options, transport });
}
