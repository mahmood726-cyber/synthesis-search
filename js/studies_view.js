// Port of allsearch/studies_view.py: the trial-by-trial part of a results page. HTML strings
// identical to Python's.
import * as eutils from "./eutils.js";
import * as registry from "./registry.js";
import * as report from "./report.js";
import * as studies from "./studies.js";
import { stampMinutes } from "./clock.js";
import { ValueError } from "./errors.js";
import { commas, escape, pyStr, replace1 } from "./pyfmt.js";
import { cmpCodePoints } from "./pystr.js";

export const PAPERS_SHOWN = 6;
export const GROUPS = [
  ["not_retrieved", "Linked paper your PubMed search did not retrieve", "bad", true,
   "Worth a look: your search retrieved no linked paper, or missed every paper the " +
   "registry names as the trial's results. A paper may fall outside your filters."],
  ["retrieved", "Linked paper your PubMed search retrieved", "good", false,
   "The links come from identifiers the sources record; their accuracy has not been " +
   "measured."],
  ["no_paper", "No linked paper found", "warn", false,
   "This does not mean unpublished: neither source records a link."],
];

const trialLink = (number) => {
  const n = escape(number);
  return `<a href="${registry.SITE}${n}" rel="noopener noreferrer">${n}</a>`;
};

const words = (code) => escape(code.replace(/_/g, " ").toLowerCase());

function paper(found, papers) {
  const record = papers.get(found.pmid) ?? {};
  const state = found.retrieved ? "<span class='tag good'>in your search</span>"
    : "<span class='tag bad'>not in your search</span>";
  return `<li>${state} ${escape(record.title || "Title unavailable")} ` +
    `<span class='mut'>${escape(record.year ?? "")}</span> ` +
    `${report.link(found.pmid)}<br><span class='mut'>Link: ` +
    `${escape(found.evidence.join("; "))}</span></li>`;
}

function card(trial, papers) {
  const facts = [words(trial.status), words(trial.type)];
  if (trial.allocation === "RANDOMIZED") facts.push("randomised");
  if (trial.enrolment !== null) {
    facts.push(`${escape(pyStr(trial.enrolment))} participants ` +
      `(${words(trial.enrolment_type) || "type not given"})`);
  }
  if (trial.completion) facts.push(`primary completion ${escape(trial.completion)}`);
  const posted = trial.has_results ? "<span class='tag good'>results posted on the registry</span>" : "";
  let shown = trial.papers.slice(0, PAPERS_SHOWN).map((f) => paper(f, papers)).join("");
  const more = trial.papers.length - PAPERS_SHOWN;
  if (more > 0) shown += `<li class='mut'>${more} more linked papers not shown here.</li>`;
  return `<div class='card'><b>${escape(trial.title) || "Untitled"}</b>` +
    `<p class='mut'>${trialLink(trial.nct)} · ${facts.filter((f) => f).join(" · ")}</p>` +
    `${posted}${shown ? `<ul>${shown}</ul>` : ""}</div>`;
}

/** found: Registry.search(); linked: studies.link(). */
export function render(found, linked) {
  const { groups } = linked, shown = found.trials.length, total = found.total;
  const out = ["<h2>Trials: PubMed and ClinicalTrials.gov together</h2>"];
  if (total > shown) {
    out.push(`<p class='card bad'><b>Incomplete:</b> the registry reports ${commas(total)} trials ` +
      `and only the first ${commas(shown)} were taken. Narrow the registry search.</p>`);
  }
  const tiles = [["Trials from the registry", shown]];
  for (const [key, title] of GROUPS) tiles.push([title, groups[key].length]);
  out.push("<div class='tiles'>" + tiles.map(([t, n]) =>
    `<div class='tile'><span class='mut'>${escape(t)}</span><b>${commas(n)}</b></div>`).join("") + "</div>");
  for (const [key, title, tone, open, meaning] of GROUPS) {
    const cards = groups[key].map((t) => card(t, linked.papers)).join("");
    out.push(`<details class='card'${open ? " open" : ""}><summary class='${tone}'>` +
      `${escape(title)} (${groups[key].length})</summary><p class='mut'>${meaning}</p>` +
      `${cards || "<p>None.</p>"}</details>`);
  }
  const others = linked.other_trials;
  const items = [...others.entries()].sort((a, b) => cmpCodePoints(a[0], b[0])).map(([n, ids]) =>
    `<li>${trialLink(n)} named by ` + ids.slice(0, 5).map((p) => report.link(p)).join(", ") +
    (ids.length > 5 ? ` and ${ids.length - 5} more` : "") + "</li>").join("");
  const scope = linked.named_read >= linked.named_total ? `all ${commas(linked.named_total)}`
    : `only ${commas(linked.named_read)} of ${commas(linked.named_total)}`;
  out.push(`<details class='card'><summary class='warn'>Trials your PubMed results name that ` +
    `the registry search did not return (${others.size})</summary><p class='mut'>Read ` +
    `from ${scope} of your results that carry a ClinicalTrials.gov number. Some may be ` +
    `outside your topic.</p><ul>${items || "<li>None.</li>"}</ul></details>`);
  const sent = Object.entries(found.sent).map(([k, v]) => `${k}=${pyStr(v)}`).join("; ");
  const when = stampMinutes();
  out.push(
    "<div class='card'><p><b>Registry receipt.</b> Sent: <code>" + escape(sent) + "</code></p>" +
    `<p class='mut'>Registry data processed ${escape(found.data_timestamp)}; retrieved ` +
    `${when}. Source: ClinicalTrials.gov, U.S. National Library of Medicine. Only selected ` +
    "fields are shown, and Synthesis Search added the links and grouping. Links come only from " +
    "identifiers the two sources record; their accuracy has not been measured here. " +
    "<b>Not searched:</b> WHO ICTRP and other registries (load a WHO export on the " +
    "<a href='/who'>WHO trial registers</a> page), regional databases and other " +
    "literature sources.</p></div>");
  return out.join("");
}

/** The HTML for one run. A failure is shown in place; it never hides PubMed results. */
export async function section(client, query, terms, registryClient, limit = null) {
  const dated = !limit ? "" :
    `<p class='card warn'><b>Your strategy has a date limit</b> (${escape(limit[0])} to ` +
    `${escape(limit[1])}); the registry search has none. Papers outside it show as not ` +
    "retrieved.</p>";
  let found;
  try {
    found = await registryClient.search(terms);
  } catch (error) {
    if (!(error instanceof registry.RegistryError || error instanceof ValueError)) throw error;
    return "<h2>Trials: PubMed and ClinicalTrials.gov together</h2><p class='card bad'><b>" +
      `ClinicalTrials.gov was not searched.</b> ${escape(error.message)}</p>`;
  }
  let linked;
  try {
    linked = await studies.link(client, query, found.trials);
  } catch (error) {
    if (!(error instanceof eutils.PubMedError)) throw error;
    const items = found.trials.map((t) => `<li>${trialLink(t.nct)} ${escape(t.title)}</li>`).join("");
    return "<h2>Trials from ClinicalTrials.gov, not linked to PubMed</h2><p class='card bad'>" +
      `<b>Linking did not finish.</b> ${escape(error.message)}</p><div class='card'>` +
      `<p>${found.trials.length} of ${found.total} trials</p><ul>${items}</ul></div>`;
  }
  return replace1(render(found, linked), "</h2>", `</h2>${dated}`);
}
