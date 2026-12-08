// Port of the parts of allsearch/web.py that need only PubMed: the translation page, the
// results page (run_view without registers), and their helpers. Pages are HTML strings,
// identical to Python's.
import { CSS, FOOT, HEADER, LINK_LIMIT, LISTED, MOST, NO_FIELD, ROUTINE, SHOWN } from "./generated.js";
import * as eutils from "./eutils.js";
import * as inputs from "./inputs.js";
import * as lint from "./lint.js";
import * as ovid from "./ovid.js";
import * as receipt from "./receipt.js";
import { Once, ahead } from "./registry.js";
import * as report from "./report.js";
import * as studiesView from "./studies_view.js";
import * as xray from "./xray.js";
import { translation } from "./translation.js";
import { link as downloadLink } from "./downloads.js";
import { today } from "./clock.js";
import { commas, escape, quotePlus, replace1 } from "./pyfmt.js";
import { WORD, cpLen, pyStrip } from "./pystr.js";
import { ValueError } from "./errors.js";

export { translation, CSS, FOOT, HEADER };

/** What a person is told when something cannot be done. */
export function problem(message) {
  return `<div class='card bad'><p class='big'>Could not do that</p><p>${escape(message)}</p></div>`;
}

/** [line, text] for everything written that is not searched, or may lose records. */
export function leftOut(rows) {
  const out = [];
  for (const r of rows) for (const n of r.notes) if (n.dropped || n.effect === "may lose records") out.push([r.number, n.text]);
  return out;
}

export function leftOutList(items) {
  const shown = items.slice(0, LISTED).map(([number, text]) => `<li>line ${number}: ${report.short(text)}</li>`).join("");
  const more = items.length > LISTED ? `<li>and ${items.length - LISTED} more, shown beside the lines</li>` : "";
  return `<ul>${shown}${more}</ul>`;
}

/** For the top of a results page: empty if the strategy is searched whole. */
export function leftOutCard(rows) {
  const items = leftOut(rows);
  if (!items.length || !rows[rows.length - 1].query) return "";
  return "<div class='card'><p class='big bad'>Searched, but not as it is written</p>" +
    `${leftOutList(items)}</div>`;
}

/** What was taken out of the pasted text before it was read. */
export function countsNote(count, notes = 0, headers = 0) {
  const said = [];
  if (headers) said.push(`${headers} header line(s) above line 1 were left out.`);
  if (count) said.push(`A result count was removed from the end of all ${count} lines.`);
  if (notes) said.push(`${notes} line(s) holding only a note in square brackets were left out.`);
  return said.map((s) => `<div class='card'><p class='warn'>${s}</p></div>`).join("");
}

/** 3: part of what was written is not searched; 2: worth reading; 1: the usual difference. */
export function weight(note) {
  if (note.dropped || note.effect === "may lose records") return 3;
  return ROUTINE.some((k) => note.text.includes(k)) ? 1 : 2;
}

const LABELLED = new RegExp(`[./]|(?<!${WORD})(?:limit|use)(?!${WORD})`, "iu");

export function unlabelled(row) {
  return !row.refused && !row.combines && !LABELLED.test(row.text);
}

const maxOf = (xs) => xs.reduce((a, b) => (b > a ? b : a), xs[0]);

/** Plain text to keep: Ovid lines, the PubMed query, the differences, a methods paragraph. */
export function translationRecord(raw, rows) {
  const final = rows[rows.length - 1];
  const day = today();
  const out = ["Synthesis Search translation record", `Date: ${day}`, "", "Ovid MEDLINE lines as pasted:"];
  for (const r of rows) out.push(`${r.number}. ${r.text}`);
  out.push("", "PubMed query (last line):", final.query, "", "Differences from Ovid:");
  const notes = [];
  for (const r of rows) for (const n of r.notes) notes.push([r.number, n]);
  const lines = notes.map(([number, n]) => `line ${number} [${n.effect}${n.dropped ? "; NOT SEARCHED" : ""}]: ${n.text}`);
  out.push(...(lines.length ? lines : ["none recorded"]));
  const omitted = notes.filter(([, n]) => n.dropped).map(([number]) => number);
  const paragraph =
    `An Ovid MEDLINE strategy of ${rows.length} lines was translated to PubMed syntax by ` +
    `Synthesis Search on ${day}; each line was translated on its own and the translation is not ` +
    "identical to the Ovid search, because PubMed has no equivalent of some Ovid " +
    "features (for example, Ovid's multi-purpose field and its subject-heading " +
    "explosion). " +
    (omitted.length
      ? `Parts of line(s) ${[...new Set(omitted)].sort((a, b) => a - b).join(", ")} could not be ` +
        "expressed and were left out. "
      : "") +
    "The full PubMed query and each difference are recorded above. The search was " +
    "not run when this record was made: record the date you run it, the database " +
    "(PubMed, via the NCBI interface) and the number of records found.";
  out.push("", "Paragraph for the methods (PRISMA-S item 8, search strategies):", paragraph, "");
  return out.join("\n");
}

/** The translation page for a strategy (a list of line strings). */
export function translationView(raw) {
  const rows = translation(raw);
  const final = rows[rows.length - 1];
  const faults = lint.lint(raw);
  const unused = lint.unused(faults);
  const missing = leftOut(rows);
  const bare = rows.filter((r) => unlabelled(r)).map((r) => r.number);
  let head;
  if (final.query && unused.length) {
    head = "<p class='big bad'>Only part of this strategy would be searched</p>" +
      `<p>The last line never uses line(s) ${unused.join(", ")}.</p>` +
      `${missing.length ? leftOutList(missing) : ""}`;
  } else if (final.query && missing.length) {
    head = "<p class='big bad'>Searchable, but not as it is written</p>" + `${leftOutList(missing)}`;
  } else if (final.query && bare.length) {
    head = `<p class='big warn'>Searchable, but check line(s) ${bare.join(", ")}</p>` +
      `<p>${escape(NO_FIELD)}</p>`;
  } else if (final.query && lint.joins(faults).length) {
    head = `<p class='big warn'>Searchable, but check line(s) ${lint.joins(faults).map((f) => f.line).join(", ")}</p>`;
  } else if (final.query) {
    head = "<p class='big good'>The strategy can be searched</p>";
  } else {
    head = "<p class='big bad'>The strategy cannot be searched yet</p>" +
      `<p>${escape(final.refused)}</p>` +
      "<p class='mut'>A line that is not understood stops the search. Ovid lines look " +
      "like <code>exp Heart Failure/</code> or <code>sacubitril.ti,ab.</code>; " +
      "load an example above to see a whole strategy.</p>";
  }
  if (final.query) {
    head += lint.joins(faults).map((f) => `<p class='warn'>Line ${f.line} ${escape(f.message)}.</p>`).join("");
  }
  const classes = { 0: 0, 1: 0, 2: 0, 3: 0, refused: 0 };
  const readFirst = [];
  for (const r of rows) {
    if (r.refused) { classes.refused++; readFirst.push(r.number); continue; }
    const w = maxOf([...r.notes.map(weight), ...(unlabelled(r) ? [2] : []), 0]);
    classes[w]++;
    if (w >= 2) readFirst.push(r.number);
  }
  const summary = `<p class='mut'>${rows.length} lines: ${classes[0]} translated exactly, ` +
    `${classes[1]} with the usual PubMed differences, ${classes[2]} wider or different ` +
    `than Ovid, ${classes[3]} with a part not searched, ${classes.refused} refused.` +
    (readFirst.length ? ` Read these first: line(s) ${readFirst.slice(0, 30).join(", ")}` +
      `${readFirst.length > 30 ? " and more" : ""}.` : "") + "</p>";
  const out = [`<h2 id='translation'>Translation</h2><div class='card'>${head}${summary}</div>`,
    "<div class='card scroll'><table class='stack'><tr><th>Line</th><th>Ovid</th>" +
    "<th>In PubMed</th></tr>"];
  for (const r of rows) {
    let cell;
    if (r.refused) {
      cell = `<span class='tag bad'>Refused</span><p class='bad'>${escape(r.refused)}</p>`;
    } else {
      let w = maxOf([...r.notes.map(weight), 0]);
      if (unlabelled(r)) w = Math.max(w, 2);
      const limitDropped = r.notes.some((n) => n.dropped && n.text.startsWith("limit not translated"));
      const [tone, label] = {
        0: ["good", "Translated"],
        1: ["mut", "Translated (usual PubMed difference)"],
        2: ["warn", "Translated, wider or different than Ovid"],
        3: ["bad", limitDropped ? "Limit NOT applied" : "Part of this line is not searched"],
      }[w];
      cell = `<span class='tag ${tone}'>${label}</span>`;
      if (r.combines) cell += "<p class='mut'>Joins earlier lines</p>";
      else if (cpLen(r.query) <= 220) cell += `<p><code>${escape(r.query)}</code></p>`;
      else cell += `<details><summary>Show query</summary><code>${escape(r.query)}</code></details>`;
      if (r.heading) {
        cell += "<p class='warn'>Subject heading: whether PubMed recognises it is " +
          "checked only when you run the search.</p>";
      }
      if (unlabelled(r)) cell += `<p class='warn'>${escape(NO_FIELD)}</p>`;
      const usual = r.notes.filter((n) => weight(n) === 1);
      cell += r.notes.filter((n) => weight(n) > 1).map((n) =>
        `<p class='${weight(n) === 3 ? "bad" : "warn"}'>${escape(n.effect)}: ${report.short(n.text)}</p>`).join("");
      if (usual.length) {
        cell += `<details><summary class='mut'>${usual.length} usual PubMed ` +
          `difference${usual.length === 1 ? "" : "s"}</summary>` +
          usual.map((n) => `<p class='mut'>${escape(n.effect)}: ${report.short(n.text)}</p>`).join("") + "</details>";
      }
    }
    out.push(`<tr${r.refused ? " class=refused" : ""}><td data-l='Line'>${r.number}` +
      `</td><td data-l='Ovid'><code>${report.short(r.text)}</code></td>` +
      `<td data-l='In PubMed'>${cell}</td></tr>`);
  }
  out.push("</table></div>");
  if (faults.length) {
    out.push("<h2>Strategy faults</h2><div class='card'>" + faults.map((f) =>
      `<p><span class='tag ${f.level === "error" ? "bad" : "warn"}'>${escape(f.level)}</span> ` +
      `line ${f.line}: ${escape(f.message)}</p>`).join("") + "</div>");
  }
  if (final.query) {
    const query = final.query;
    const open = cpLen(query) <= LINK_LIMIT
      ? `<p><a href='https://pubmed.ncbi.nlm.nih.gov/?term=${escape(quotePlus(query))}' ` +
        "rel='noopener noreferrer'>Open this query in PubMed</a></p>"
      : "";
    const record = translationRecord(raw, rows);
    const keep = downloadLink("Download the translation record (text)", record,
      `synthesis-search-translation-${today()}.txt`, "text/plain;charset=utf-8");
    out.push("<details class='card'><summary>The whole PubMed query</summary>" +
      `<p><code>${escape(query)}</code></p></details>${open}` +
      "<div class='card'><h3>To keep with your review</h3>" +
      `<p>${keep}</p><p class='mut'>It holds your Ovid lines, the PubMed query, ` +
      "every difference listed above, and a paragraph for the search section of " +
      "a report (PRISMA-S item 8). Select all in the box to copy.</p>" +
      "<textarea readonly rows='8' aria-label='Translation record' " +
      `style='width:100%'>${escape(record)}</textarea></div>` +
      "<p class='mut'>Running the search also asks NCBI's MeSH database about some " +
      "headings, which can add terms to this query.</p>");
  }
  return out.join("");
}

/** The first records PubMed returns, so there is something to read. */
export async function recordsView(client, result) {
  let total, ids, details;
  try {
    [total, ids] = await client.search(result.query, SHOWN);
    details = await client.describe(ids);
  } catch (error) {
    if (!(error instanceof eutils.PubMedError)) throw error;
    return `<p class='warn'>The records could not be listed: ${escape(error.message)}</p>`;
  }
  const get = (p) => (Object.prototype.hasOwnProperty.call(details, p) ? details[p] : {});
  const items = ids.map((p) =>
    `<li>${escape(get(p).title || "Title unavailable")} ` +
    `<span class='mut'>${escape(get(p).year ?? "")}</span> ` +
    `${report.link(p)}</li>`).join("");
  const query = result.query;
  const everything = cpLen(query) <= LINK_LIMIT
    ? `<p><a href='https://pubmed.ncbi.nlm.nih.gov/?term=${escape(quotePlus(query))}'` +
      " rel='noopener noreferrer'>See all of them in PubMed</a></p>"
    : "";
  return `<h2>Records found</h2><div class='card'><p class='mut'>${ids.length} of ${commas(total)}, in ` +
    `the order PubMed returns them.</p>${everything}<ol>${items}</ol></div>`;
}

/** Buttons that save every record, or why that cannot be done. */
export function downloadCard(typed, records) {
  if (!records) return "";
  if (records > MOST) {
    return `<div class='card'><b>Download</b><p class='warn'>${commas(records)} records is more ` +
      `than the ${commas(MOST)} PubMed hands out for one search. Narrow the search, ` +
      "or split it by date and download each part.</p></div>";
  }
  return "<form class='card' method='post' action='/export'>" +
    "<b>Take the records to your screening tool</b>" +
    `<textarea name='strategy' hidden>\n${escape(typed)}</textarea>` +
    "<p><button name='format' value='nbib'>Download all records (PubMed .nbib)</button> " +
    "<button name='format' value='pmids'>PubMed IDs only (.txt)</button></p>" +
    "<p class='mut'>PubMed records only. The search is run again for the download, so " +
    "the number can differ if PubMed has changed. All records are saved, or none.</p>" +
    "</form>";
}

/** A way back to the search form with everything still in it. */
export function editForm(typed, known, terms, words, counts, who = [], portal = ["", ""],
                         isrctnOn = false, ctisOn = false, euctrOn = false) {
  who = typeof who === "string" ? [who] : [...(who || [])];
  const kept = [["strategy", typed], ["known", known.join("\n")], ["europepmc", words]];
  for (const value of who) kept.push(["who", value]);
  kept.push(["who_terms", portal[0]], ["who_date", portal[1]], ["isrctn", isrctnOn ? "1" : ""],
    ["ctis", ctisOn ? "1" : ""], ["euctr", euctrOn ? "1" : ""]);
  for (const [name, value] of Object.entries(terms || {})) kept.push([name, value]);
  kept.push(["counts", counts ? "1" : ""]);
  const fields = kept.filter(([, value]) => value)
    .map(([name, value]) => `<textarea name='${escape(name)}' hidden>\n${escape(value)}</textarea>`).join("");
  return `<form method='post' action='/translate'>${fields}<p><button>Change this search` +
    "</button> <a href='/'>Start a new search</a></p></form>";
}

/**
 * What each register would be sent for the words typed, before anything runs. Only
 * ClinicalTrials.gov is part of this build (the other registers are ticked boxes in the Python).
 */
export function registerPreview(terms) {
  terms = terms || {};
  const names = ["condition", "intervention", "other"];
  const boxes = names.map((k) => pyStrip(terms[k] || ""));
  if (!boxes.some((b) => b)) return "";
  const text = names.map((k, i) => [k, boxes[i]]).filter(([, v]) => v).map(([k, v]) => `${k}: ${v}`).join(" | ");
  return "<details class='card' open><summary>What each register would be sent</summary>" +
    `<ul><li><b>${escape("ClinicalTrials.gov")}</b>: <code>${escape(text)}</code></li></ul>` +
    "<p class='mut'>An OR is run as separate searches (shown with &ldquo;|&rdquo; between them) " +
    "whose trials are joined. PubMed is sent the query above.</p></details>";
}

/**
 * The results page. `known` is the list of PMIDs (strings). terms ({condition, intervention,
 * other}) with registry (a Registry) adds the ClinicalTrials.gov trials, grouped by their linked
 * papers. The other registers, Europe PMC and WHO files are not part of this build: asking for
 * them throws.
 */
export async function runView(raw, known, client, { terms = null, registry = null, words = "", typed = null,
  lineCounts = false, who = null, whoValue = [], note = "", portal = ["", ""] } = {}) {
  const asked = terms && Object.values(terms).some((v) => pyStrip(v)) ? terms : null;
  if (pyStrip(words) || who || (asked && !registry)) {
    throw new ValueError("searching registers, Europe PMC or WHO files is not part of the browser build");
  }
  let registryClient = null;
  if (asked) {
    registryClient = new Once(registry); // both uses of the trial list share one search
    ahead(registryClient, asked); // the registry is asked while PubMed is read
  }
  const result = await xray.xray(raw, known, client, { title: "Results for your search", lineCounts });
  let listed = await recordsView(client, result);
  const limit = xray.dateLimit(ovid.parse(raw)); // as the Python page computes it (it raises the same errors)
  if (asked) listed = (await studiesView.section(client, result.query, asked, registryClient, limit)) + listed;
  result.requests = client.used; // the receipt counts the listing and linking too
  let html = report.render(result);
  // The same look and header as every other page (the report module's own page stays plain).
  html = replace1(html, `<style>${report.CSS}</style></head><body><main>`, `<style>${CSS}</style></head><body>${HEADER}<main>`);
  html = replace1(html, "</main></body></html>", `${FOOT}</main></body></html>`);
  typed = typed === null ? raw.join("\n") : typed;
  const receiptHtml = receipt.card(receipt.build({ search: result, ctgov: registryClient ? registryClient.firstFound() : null,
    words, asked: Boolean(asked) }));
  let back = note + editForm(typed, known, terms, words, lineCounts, whoValue, portal, false, false, false);
  back += countsNote(inputs.countsRemoved(typed), inputs.notesRemoved(typed), inputs.headersRemoved(typed));
  back += leftOutCard(translation(raw));
  const withDownload = downloadCard(typed, result.records) + listed;
  // The caveats come straight after the numbers; the long lists follow them; the receipt,
  // a technical record, comes last.
  html = replace1(html, "<main>", `<main>${back}`);
  const marks = ["<h2>Terms PubMed does not recognise</h2>", "<h2>Records for each line</h2>",
    "<h2>Why studies were missed</h2>"].map((h) => html.indexOf(h)).filter((i) => i >= 0);
  if (marks.length) {
    const at = Math.min(...marks);
    html = html.slice(0, at) + withDownload + html.slice(at);
  } else {
    html = replace1(html, "<h2>How much these numbers can bear</h2>", `${withDownload}<h2>How much these numbers can bear</h2>`);
  }
  return replace1(html, FOOT, "<details class='card'><summary>Technical record (receipt)" +
    `</summary>${receiptHtml}</details>${FOOT}`);
}
