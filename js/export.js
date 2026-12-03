// Port of allsearch/export.py: download a search's records for screening software.
// Everything or nothing: a partial file would quietly drop records from a review.
import * as headings from "./headings.js";
import * as ovid from "./ovid.js";
import { commas } from "./pyfmt.js";
import { ValueError } from "./errors.js";
import { pyRepr } from "./pystr.js";

export const MOST = 10_000; // PubMed's search service hands out no more identifiers than this
export const FORMATS = { nbib: "nbib", pmids: "txt" }; // format: file name ending

export class ExportError extends ValueError {
  constructor(message) { super(message); this.name = "ExportError"; }
}

/** All the records of a strategy, searched as the run page searches it. */
export async function everyPmid(client, lines) {
  const [, , count, ids] = await headings.search(client, ovid.parse(lines), MOST);
  if (count > MOST) {
    throw new ExportError(`the search returns ${commas(count)} records and PubMed's service gives out at most ` +
      `${commas(MOST)}. Nothing was saved. Narrow the search, or split it by date and ` +
      "download each part.");
  }
  if (!count) throw new ExportError("the search returns no records: there is nothing to save");
  if (ids.length !== count || new Set(ids).size !== count) {
    throw new ExportError(`PubMed reported ${commas(count)} records but listed ${commas(new Set(ids).size)}. ` +
      "Nothing was saved.");
  }
  return ids;
}

/** [file text, number of records]. */
export async function exportRecords(client, lines, form = "nbib") {
  if (!Object.prototype.hasOwnProperty.call(FORMATS, form)) throw new ExportError(`unknown download format ${pyRepr(String(form))}`);
  const ids = await everyPmid(client, lines);
  const text = form === "nbib" ? await client.medline(ids) : ids.map((p) => `${p}\n`).join("");
  return [text, ids.length];
}
export { exportRecords as export_ };
