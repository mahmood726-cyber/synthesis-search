// The small surface the browser app calls. Each function returns {status, html} (or, for a
// download, {status, kind: "file", name, text}). `html` is the body that goes inside the page
// shell (what web.py passes to page()); the shell, form and navigation belong to the app.
import { MAX_LINES, MAX_LINE_CHARS, MAX_PMIDS, MOST } from "./generated.js";
import * as eutils from "./eutils.js";
import * as exportMod from "./export.js";
import * as inputs from "./inputs.js";
import { StrategyError } from "./ovid.js";
import { Untranslatable } from "./pubmed.js";
import * as views from "./views.js";
import { today } from "./clock.js";
import { ValueError } from "./errors.js";
import { commas } from "./pyfmt.js";
import { pyStrip } from "./pystr.js";

export { MOST };

// Python's (ValueError, PubMedError, OSError): what is explained to the person rather than a fault.
function isExpected(error) {
  return error instanceof ValueError || error instanceof StrategyError || error instanceof Untranslatable ||
    error instanceof eutils.PubMedError || error instanceof eutils.NetworkError || error?.constructor === Error;
}

// Python's f"AllSearch failed ({type(error).__name__}: {error})" for a fault of ours.
const fault = (error) => ({ status: 500, html: views.problem(`AllSearch failed (${error?.name ?? "Error"}: ${error?.message ?? error})`) });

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

function checked(text, raw) {
  return views.countsNote(inputs.countsRemoved(text), inputs.notesRemoved(text)) + views.translationView(raw);
}

/** The translation page for what was typed: {status, html}. Nothing is sent anywhere. */
export function translateView(text) {
  try {
    return { status: 200, html: checked(text, readStrategy(text)) };
  } catch (error) {
    if (isExpected(error)) return { status: 200, html: views.problem(error.message) };
    return fault(error);
  }
}

/**
 * Run the search on PubMed: {status, html}. knownText is one PMID per line; options:
 * {counts: count the records of every line}. client comes from makeClient.
 */
export async function runView(text, knownText, client, options = {}) {
  try {
    const raw = readStrategy(text);
    const studies = inputs.pmids(knownText ?? "", "Known studies");
    if (studies.length > MAX_PMIDS) throw new ValueError(`at most ${MAX_PMIDS} known studies can be given here`);
    if (!views.translation(raw)[raw.length - 1].query) return { status: 200, html: checked(text, raw) };
    return { status: 200, html: await views.runView(raw, studies, client, { typed: text, lineCounts: Boolean(options.counts), note: options.note ?? "" }) };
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
    if (!views.translation(raw)[raw.length - 1].query) return { status: 200, html: checked(text, raw) };
    const [body, count] = await exportMod.exportRecords(client, raw, format);
    return { status: 200, kind: "file", text: body,
             name: `allsearch-pubmed-${today()}-${count}-records.${exportMod.FORMATS[format]}` };
  } catch (error) {
    if (isExpected(error)) return { status: 200, html: views.problem(error.message) };
    return fault(error);
  }
}

/**
 * A fetch-based transport for makeClient: POSTs the parameters (form-encoded, as the Python
 * client does) and returns the body text. No User-Agent and no e-mail address are sent.
 */
export function fetchTransport(fetchImpl = globalThis.fetch) {
  return async (endpoint, params) => {
    let response;
    try {
      response = await fetchImpl(eutils.BASE + endpoint, {
        method: "POST", body: new URLSearchParams(Object.entries(params).map(([k, v]) => [k, String(v)])),
        headers: { "Content-Type": "application/x-www-form-urlencoded" },
      });
    } catch (error) {
      throw new eutils.NetworkError(error?.name ?? "Error", error?.message ?? String(error));
    }
    if (!response.ok) throw new eutils.HttpError(response.status, response.statusText);
    try {
      return await response.text();
    } catch (error) {
      throw new eutils.NetworkError(error?.name ?? "Error", error?.message ?? String(error));
    }
  };
}

/** A PubMed client: transport(endpoint, params) -> body text. options: budget, delay, retries, sleep, clock, polite. */
export function makeClient(transport = fetchTransport(), options = {}) {
  return new eutils.PubMed({ ...options, transport });
}
