// Port of allsearch/receipt.py for a PubMed run, with or without ClinicalTrials.gov: build() takes
// the search, the ClinicalTrials.gov answer (or that it was asked and gave none) and the words
// typed for Europe PMC, which only appear as text; card() renders it. The other registers'
// parts of build() (WHO, ISRCTN, CTIS, EUCTR, merged trials) are not ported.
import { base64, sha256Hex, utf8 } from "./bytes.js";
import { stampSeconds } from "./clock.js";
import { commas, escape, jsonDumps } from "./pyfmt.js";
import { pyStrip } from "./pystr.js";

export const SCHEMA = "allsearch-receipt-1";
export const NOT_PROOF = "This receipt is not a signature and is not proof. A fingerprint only shows a " +
  "file has not changed since it was read here: not that the file is genuine, that " +
  "the search was good, or that no other search was made or file left out. Anyone " +
  "can write a receipt.";
export const NOTE = NOT_PROOF + " Registers are joined on recorded numbers only.";
export const NOT_SEARCHED = "Not searched by this run: other registers and databases, regional " +
  "databases, and any source not named in this receipt.";

/** The receipt as an object. */
export function build({ search = null, ctgov = null, words = "", ctgovError = "", asked = false } = {}) {
  const out = { schema: SCHEMA, created_utc: stampSeconds(), not_proof: NOT_PROOF, note: NOTE, not_searched: NOT_SEARCHED };
  if (search) {
    out.pubmed = { query: search.query, records: search.records, requests: search.requests,
                   run_at: search.run_at, receipt: search.receipt };
  }
  if (ctgov) {
    out.clinicaltrials_gov = { sent: ctgov.sent, data_timestamp: ctgov.data_timestamp,
                               trials_taken: ctgov.trials.length, trials_reported: ctgov.total };
  } else if (asked) {
    out.clinicaltrials_gov = { failed: ctgovError || "no answer was recorded" };
  }
  if (pyStrip(words)) out.europe_pmc_words = pyStrip(words);
  return out;
}

/** [bytes, SHA-256 hex] of the file as it will be saved. */
export function encode(receipt) {
  const data = utf8(jsonDumps(receipt));
  return [data, sha256Hex(data)];
}

/** HTML: a download link that needs no script, and the file's fingerprint. */
export function card(receipt) {
  const [data, digest] = encode(receipt);
  const day = receipt.created_utc.slice(0, 10);
  const link = "data:application/json;base64," + base64(data);
  return "<div class='card'><p><b>Receipt: not a signature, not proof.</b> It records what " +
    `this run read, sent and found, and when. <a download='synthesis-search-receipt-${day}` +
    `.json' href='${link}'>Download the receipt (${commas(data.length)} bytes)</a></p>` +
    `<p class='mut'>Fingerprint (SHA-256; it shows only that the file is unchanged) <code>${digest}</code>. ` +
    `${escape(NOTE)}</p></div>`;
}
