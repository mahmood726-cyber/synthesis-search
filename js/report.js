// Port of allsearch/report.py: render an X-ray as one self-contained HTML page.
import { REPORT_CSS as CSS } from "./generated.js";
import * as lint from "./lint.js";
import * as stats from "./stats.js";
import * as suggest from "./suggest.js";
import * as wordlist from "./words.js";
import { commas, escape, percent0, pyStr as pyStrW } from "./pyfmt.js";
import { cpLen, cpSlice } from "./pystr.js";

export { CSS };

export function link(pmid) {
  const p = escape(String(pmid));
  return `<a href="https://pubmed.ncbi.nlm.nih.gov/${p}/" rel="noopener">PMID ${p}</a>`;
}
// Python name: _link
export const _link = link;

export function short(text, limit = 220) {
  return escape(cpLen(text) <= limit ? text : cpSlice(text, 0, limit) + " …");
}
export const _short = short;

function range(interval) {
  if (!interval) return "nothing to measure";
  return `95% interval ${percent0(interval[0])} to ${percent0(interval[1])}`;
}

function testSection(r) {
  const held = r.held_out ?? null;
  const out = ["<h2>How much these numbers can bear</h2><div class='card caveat'>"];
  if (!held && r.known.recall === null) {
    return out[0] + "<p>No known studies were given, so this search has not been tested. " +
      "The record count alone does not show whether it finds what it should.</p></div>";
  }
  if (held) {
    out.push(`<p><b>Held-back studies: ${held.found} of ${held.in_pubmed} found.</b> ${range(held.interval)}.</p>`);
    if (held.revealed) {
      out.push("<p class='warn'>The missed ones are listed, so they can no longer test a " +
        "changed search: " + (held.missed.map(link).join(", ") || "none") + "</p>");
    } else {
      out.push("<p class='mut'>Which ones were missed is not shown. Every look at this " +
        "number followed by a change to the search weakens the test.</p>");
    }
  } else {
    out.push("<p class='mut'>No studies were held back, so this is a weak test: if any known study " +
      "helped write this search, finding it proves little.</p>");
  }
  out.push("<p class='mut'>A short list of known studies leaves a wide range. For the lower end of the " +
    `range to reach 95%, at least ${stats.neededWithoutAMiss()} independent known studies must all ` +
    "be found. The range assumes the studies are independent, so it is a little optimistic.</p></div>");
  return out.join("");
}

const many = (count, word) => `${count} ${word}${count === 1 ? "" : "s"}`;

function lineCounts(r) {
  const counts = (r.receipt || {}).line_counts;
  if (!counts || !counts.length) return "";
  const rows = counts.map((c) =>
    `<tr><td>${c.line}</td><td><code>${short(r.strategy[c.line - 1], 140)}</code>` +
    `</td><td class='n'>${c.records === null ? "-" : commas(c.records)}</td>` +
    `<td>${escape(c.note)}</td></tr>`).join("");
  return "<h2>Records for each line</h2><div class='card scroll'><table><tr><th>Line</th>" +
    "<th>Strategy line</th><th class='n'>PubMed records</th><th></th></tr>" +
    `${rows}</table><p class='mut'>PubMed's counts today. Ovid's will differ: PubMed ` +
    "is searched differently and has newer records.</p></div>";
}

function suggestions(r) {
  const found = suggest.headings(r);
  if (!found.length) return "";
  const out = ["<div class='card'><b>Subject headings you could consider</b>"];
  const filters = wordlist.trialFilters(r.strategy);
  for (const [number, stopped, items] of found) {
    const studies = stopped === 1 ? "1 known study" : `${stopped} known studies`;
    if (filters.has(number)) {
      out.push(`<p>Line ${number} stops ${studies}. It is a trial filter, so no headings or words are ` +
        "suggested for it: a topic term added there lets any kind of study through. Read those " +
        "records to see why the filter does not catch them.</p>");
      continue;
    }
    if (!items.length) {
      out.push(`<p>Line ${number} stops ${studies}. Their records carry no further subject heading ` +
        "to suggest: look for words in the titles below.</p>");
      continue;
    }
    out.push(`<p>Line ${number} stops ${studies}. Headings on those records that your strategy does ` +
      "not name:</p><ul>" + items.map(([line, count]) =>
        `<li><code>${escape(line)}</code> on ${count} of ${stopped}</li>`).join("") + "</ul>");
  }
  out.push("<p class='mut'>Nothing has been changed. Add a heading only if it means the same idea as that line: some belong to your other ideas. A search changed this way is fitted to the studies you listed, so test it on studies you held back. How many more records a heading brings is not known until you run it.</p></div>");
  return out.join("");
}

function wordCard(r) {
  const out = [];
  const filters = wordlist.trialFilters(r.strategy);
  for (const [number, stopped, forms, others] of wordlist.words(r)) {
    if (filters.has(number) || !(forms.length || others.length)) continue;
    out.push(`<p>Line ${number}</p>`);
    for (const [label, items] of [["Other forms of a word in this line", forms],
      ["Other words in their titles and keywords", others]]) {
      if (items.length) {
        out.push(`<p class='mut'>${label}</p><ul>` + items.map(([word, count]) =>
          `<li><code>${escape(word)}.ti,ab.</code> on ${count} of ${stopped}</li>`).join("") + "</ul>");
      }
    }
  }
  if (!out.length) return "";
  return "<div class='card'><b>Words you could consider</b><p class='mut'>Words on the missed records " +
    "that your strategy does not search.</p>" + out.join("") +
    "<p class='mut'>Nothing has been changed. Many of these will be noise: add a word only if it means " +
    "the same idea as that line, then test on studies you held back.</p></div>";
}

export function render(r) {
  const known = r.known;
  const recall = known.recall;
  const out = ["<!doctype html><html lang='en'><head><meta charset='utf-8'>",
    "<meta name='viewport' content='width=device-width,initial-scale=1'>",
    "<meta http-equiv='Content-Security-Policy' content=\"default-src 'none'; " +
    "style-src 'unsafe-inline'\">",
    `<title>Search X-ray: ${escape(r.title)}</title><style>${CSS}</style></head><body><main>`,
    `<p class='mut'>Search X-ray · ${escape(r.source)} · ${escape(r.run_at)}</p>`,
    `<h1>${escape(r.title)}</h1>`];
  if (r.status !== "complete") {
    out.push(`<p class='card bad'><b>Incomplete report.</b> ${escape(r.incomplete_reason)}</p>`);
  }
  const tone = recall === null ? "mut" : recall === 1 ? "" : "warn";
  const shown = recall === null ? "no known studies" : `${known.found.length} of ${known.in_pubmed}`;
  const errors = r.lint.filter((f) => f.level === "error").length;
  out.push(
    "<div class='tiles'>" +
    `<div class='tile'><span class='mut'>Records to screen (PubMed, not Ovid)</span><b>${commas(r.records)}</b></div>` +
    `<div class='tile${recall === null ? " gap" : ""}'><span class='mut'>Known studies ` +
    `found</span><b class='${tone}'>${shown}</b>` +
    `<span class='mut'>${recall !== null ? range(known.interval ?? null) + (known.not_in_pubmed.length ? ` ${known.not_in_pubmed.length} of the IDs you gave are not in PubMed and are left out of this count.` : "") : "You gave no PubMed IDs in step 2, so this search has not been tested."}</span></div>` +
    `<div class='tile${recall === null ? " gap" : ""}'><span class='mut'>Known studies ` +
    "missed</span><b>" +
    `${recall === null ? "not tested" : known.in_pubmed - known.found.length}</b></div>` +
    "<div class='tile'><span class='mut'>Strategy faults</span><b>" +
    `${r.lint.length === 0 ? "None found" : many(errors, "error") + ", " + many(r.lint.length - errors, "warning")}` +
    "</b></div></div>");
  out.push("<p class='mut'>Searched: PubMed only (not Embase, CENTRAL or Web of Science); lines written for another database were not run. \"Records to screen\" counts PubMed records matching this translation, which Ovid would not count the same way. A missed known study is a finding, not an error: it shows where the search or its translation differs from what the authors meant. Finding every known study does not show the search is complete: studies nobody knows about, and studies outside PubMed, are not counted.</p>");
  const leftOut = lint.unused(r.lint);
  if (leftOut.length) {
    out.push("<div class='card bad'><b>Part of this strategy was not searched.</b><p>The " +
      `last line never uses line(s) ${leftOut.join(", ")}.</p></div>`);
  }
  const joined = lint.joins(r.lint);
  if (joined.length) {
    out.push("<div class='card'><b class='warn'>Check how the lines are joined.</b>" +
      joined.map((f) => `<p>Line ${f.line} ${escape(f.message)}.</p>`).join("") + "</div>");
  }
  const losses = r.notes.filter((n) => n.effect === "may lose records");
  if (losses.length) {
    out.push("<div class='card bad'><b>This translation may lose records.</b>" +
      losses.map((n) => `<p>line ${n.line}: ${escape(n.text)}</p>`).join("") + "</div>");
  }
  out.push(testSection(r));
  if (known.not_in_pubmed.length) {
    out.push("<p class='warn'>Not found in PubMed at all: " + known.not_in_pubmed.map(link).join(", ") + "</p>");
  }

  if (r.unrecognised && r.unrecognised.length) {
    out.push("<h2>Terms PubMed does not recognise</h2><div class='card'>" +
      "<p>These add nothing as written. Check the spelling or the current subject " +
      "heading.</p>" + r.unrecognised.map((v) => `<span class='tag warn'><code>${escape(v)}</code></span>`).join("") +
      [...(r.repaired_headings ?? new Map())].map(([old, now]) =>
        `<p class='warn'>${escape(old)} was searched as the MeSH heading ` +
        `${escape(now)}. The figures here include that change.</p>`).join("") + "</div>");
  }

  out.push(lineCounts(r));
  out.push("<h2>Why studies were missed</h2>");
  if (recall === null) {
    out.push("<p class='card'>No known study in PubMed was given, so misses could not be looked for.</p>");
  } else if (!r.missed.length) {
    out.push("<p class='card'>No known study in PubMed was missed.</p>");
  }
  const texts = new Map(r.blocks.map((b) => [b.line, b]));
  out.push(suggestions(r));
  out.push(wordCard(r));
  for (const study of r.missed) {
    out.push(`<div class='card'><b>${escape(study.title) || "Title unavailable"}</b>` +
      `<p class='mut'>${escape(study.year)} · ${link(study.pmid)}</p>`);
    if (!study.blocked_by.length) out.push("<p class='warn'>No single condition explains this miss.</p>");
    for (const number of study.blocked_by) {
      const block = texts.get(number);
      const verb = block.wanted ? "Does not match" : "Removed by the exclusion in";
      out.push(`<p><span class='tag bad'>${verb} line ${number}</span> <code>${short(block.text)}</code></p>`);
    }
    if (study.mesh.length) {
      out.push("<p class='mut'>Indexed as: " + study.mesh.map((m) => `<span class='tag'>${escape(m)}</span>`).join("") + "</p>");
    }
    out.push("</div>");
  }

  out.push("<h2>What a record has to satisfy</h2>");
  for (const block of r.blocks) {
    const kind = block.wanted ? "Must match" : "Excluded";
    const lost = block.blocks.length ? `<span class='tag bad'>stops ${block.blocks.length} known</span>` : "";
    out.push(`<div class='card'><b>${kind}: line ${block.line}</b> ${lost}<p><code>${short(block.text)}</code></p>`);
    if (block.operands.length) {
      out.push("<div class='scroll'><table><tr><th>Part</th><th>Terms</th>" +
        "<th class='n'>Records only it adds</th><th class='n'>Known studies only it finds</th></tr>");
      const ops = block.operands.map((o, i) => [o, i]).sort((a, b) =>
        (-a[0].known_only.length + b[0].known_only.length) || (-a[0].records_only + b[0].records_only) || (a[1] - b[1]));
      for (const [op] of ops) {
        out.push(`<tr><td>line ${op.line}</td><td><code>${short(op.text, 140)}</code>` +
          `</td><td class='n'>${commas(op.records_only)}</td><td class='n'>${op.known_only.length}</td></tr>`);
      }
      out.push("</table></div><p class='mut'>A part that finds no known study can still be " +
        "the only route to an unknown one. Do not delete terms on this table alone.</p>");
    }
    out.push("</div>");
  }

  out.push("<h2>Strategy faults</h2>");
  if (!r.lint.length) {
    out.push("<p class='card'>No faults detected by the automatic checks.</p>");
  } else {
    out.push("<div class='card'>" + r.lint.map((f) =>
      `<p><span class='tag ${f.level === "error" ? "bad" : "warn"}'>${escape(f.level)}</span> ` +
      `line ${f.line}: ${escape(f.message)}</p>`).join("") + "</div>");
  }

  out.push("<h2>How the search was translated</h2>");
  out.push(`<details class='card'><summary>${r.notes.length} places where PubMed differs</summary>` +
    r.notes.map((n) => `<p>line ${n.line} · <b>${escape(n.effect)}</b> · ${escape(n.text)}</p>`).join("") + "</details>");
  if (r.pubmed_warnings.length) {
    out.push(`<details class='card'><summary>${r.pubmed_warnings.length} ` +
      `message${r.pubmed_warnings.length === 1 ? "" : "s"} from PubMed (usually ` +
      "routine, for example a note that a large result list was cut at 10,000)</summary>" +
      r.pubmed_warnings.map((w) => `<p>${escape(w.kind)}: <code>${escape(pyStrW(w.value))}</code></p>`).join("") + "</details>");
  }
  out.push("<details class='card'><summary>Original strategy</summary><ol>" +
    r.strategy.map((line) => `<li><code>${escape(line)}</code></li>`).join("") + "</ol></details>");
  out.push(`<details class='card'><summary>Exact PubMed query</summary><p><code>${escape(r.query)}</code></p></details>`);
  const receipt = r.receipt;
  if (receipt) {
    const database = receipt.database;
    const saved = receipt.result_ids !== null
      ? `${commas(receipt.result_ids.length)} PMIDs in this receipt`
      : "result list not saved (more than 10,000 records)";
    out.push("<details class='card'><summary>Receipt</summary>" +
      `<p>PubMed build <code>${escape(database.build || "not recorded")}</code>, last ` +
      `updated ${escape(database.last_update || "not recorded")}</p><p>${saved}</p>` +
      `<p>Strategy <code>${escape(receipt.strategy_sha256.slice(0, 16))}</code> · query ` +
      `<code>${escape(receipt.query_sha256.slice(0, 16))}</code> · results <code>` +
      `${escape((receipt.result_sha256 || "not recorded").slice(0, 16))}</code></p></details>`);
  }
  out.push(`<p class='mut'>${r.requests} requests to PubMed. Source: National Library of ` +
    "Medicine. Results change as PubMed is updated.</p></main></body></html>");
  return out.join("");
}
