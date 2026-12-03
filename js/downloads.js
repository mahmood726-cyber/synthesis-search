// Port of allsearch/downloads.py: link() only (a file held in the page as a data: address).
import { base64, utf8 } from "./bytes.js";
import { commas, escape } from "./pyfmt.js";

export const MAX_BYTES = 1_500_000;

/** HTML for one download, or a sentence saying the file was too large for the page. `data` is text. */
export function link(label, text, filename, mime) {
  const data = utf8(text);
  if (data.length > MAX_BYTES) {
    return `<span class='mut'>${escape(label)}: too large to hold in this page ` +
      `(${commas(data.length)} bytes); narrow the search.</span>`;
  }
  const href = `data:${mime};base64,` + base64(data);
  return `<a download='${escape(filename)}' href='${href}'>${escape(label)} (${commas(data.length)} bytes)</a>`;
}
