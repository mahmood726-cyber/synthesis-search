"""The trial-by-trial part of a results page."""
import datetime as dt
from html import escape

from . import eutils, registry, report, studies

PAPERS_SHOWN = 6
GROUPS = (
    ("not_retrieved", "Linked paper your PubMed search did not retrieve", "bad", True,
     "Worth a look: your search retrieved no linked paper, or missed every paper the "
     "registry names as the trial's results. A paper may fall outside your filters."),
    ("retrieved", "Linked paper your PubMed search retrieved", "good", False,
     "The links come from identifiers the sources record; their accuracy has not been "
     "measured."),
    ("no_paper", "No linked paper found", "warn", False,
     "This does not mean unpublished: neither source records a link."),
)


def _trial_link(number):
    n = escape(number)
    return f'<a href="{registry.SITE}{n}" rel="noopener noreferrer">{n}</a>'


def _words(code):
    return escape(code.replace("_", " ").lower())


def _paper(found, papers):
    record = papers.get(found["pmid"], {})
    state = ("<span class='tag good'>in your search</span>" if found["retrieved"]
             else "<span class='tag bad'>not in your search</span>")
    return (f"<li>{state} {escape(record.get('title') or 'Title unavailable')} "
            f"<span class='mut'>{escape(record.get('year', ''))}</span> "
            f"{report._link(found['pmid'])}<br><span class='mut'>Link: "
            f"{escape('; '.join(found['evidence']))}</span></li>")


def _card(trial, papers):
    facts = [_words(trial["status"]), _words(trial["type"])]
    if trial["allocation"] == "RANDOMIZED":
        facts.append("randomised")
    if trial["enrolment"] is not None:
        facts.append(f"{escape(str(trial['enrolment']))} participants "
                     f"({_words(trial['enrolment_type']) or 'type not given'})")
    if trial["completion"]:
        facts.append(f"primary completion {escape(trial['completion'])}")
    posted = ("<span class='tag good'>results posted on the registry</span>"
              if trial["has_results"] else "")
    shown = "".join(_paper(f, papers) for f in trial["papers"][:PAPERS_SHOWN])
    more = len(trial["papers"]) - PAPERS_SHOWN
    if more > 0:
        shown += f"<li class='mut'>{more} more linked papers not shown here.</li>"
    return (f"<div class='card'><b>{escape(trial['title']) or 'Untitled'}</b>"
            f"<p class='mut'>{_trial_link(trial['nct'])} · {' · '.join(f for f in facts if f)}</p>"
            f"{posted}{f'<ul>{shown}</ul>' if shown else ''}</div>")


def render(found, linked):
    """found: Registry.search(); linked: studies.link()."""
    groups, shown, total = linked["groups"], len(found["trials"]), found["total"]
    out = ["<h2>Trials: PubMed and ClinicalTrials.gov together</h2>"]
    if total > shown:
        out.append(f"<p class='card bad'><b>Incomplete:</b> the registry reports {total:,} trials "
                   f"and only the first {shown:,} were taken. Narrow the registry search.</p>")
    tiles = [("Trials from the registry", shown)]
    tiles += [(title, len(groups[key])) for key, title, *_ in GROUPS]
    out.append("<div class='tiles'>" + "".join(
        f"<div class='tile'><span class='mut'>{escape(t)}</span><b>{n:,}</b></div>"
        for t, n in tiles) + "</div>")
    for key, title, tone, open_, meaning in GROUPS:
        cards = "".join(_card(t, linked["papers"]) for t in groups[key])
        out.append(f"<details class='card'{' open' if open_ else ''}><summary class='{tone}'>"
                   f"{escape(title)} ({len(groups[key])})</summary><p class='mut'>{meaning}</p>"
                   f"{cards or '<p>None.</p>'}</details>")
    others = linked["other_trials"]
    items = "".join(
        f"<li>{_trial_link(n)} named by " + ", ".join(report._link(p) for p in ids[:5])
        + (f" and {len(ids) - 5} more" if len(ids) > 5 else "") + "</li>"
        for n, ids in sorted(others.items()))
    scope = (f"all {linked['named_total']:,}" if linked["named_read"] >= linked["named_total"]
             else f"only {linked['named_read']:,} of {linked['named_total']:,}")
    out.append(f"<details class='card'><summary class='warn'>Trials your PubMed results name that "
               f"the registry search did not return ({len(others)})</summary><p class='mut'>Read "
               f"from {scope} of your results that carry a ClinicalTrials.gov number. Some may be "
               f"outside your topic.</p><ul>{items or '<li>None.</li>'}</ul></details>")
    sent = "; ".join(f"{k}={v}" for k, v in found["sent"].items())
    when = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    out.append(
        "<div class='card'><p><b>Registry receipt.</b> Sent: <code>" + escape(sent) + "</code></p>"
        f"<p class='mut'>Registry data processed {escape(found['data_timestamp'])}; retrieved "
        f"{when}. Source: ClinicalTrials.gov, U.S. National Library of Medicine. Only selected "
        "fields are shown, and Synthesis Search added the links and grouping. Links come only from "
        "identifiers the two sources record; their accuracy has not been measured here. "
        "<b>Not searched:</b> WHO ICTRP and other registries (load a WHO export on the "
        "<a href='/who'>WHO trial registers</a> page), regional databases and other "
        "literature sources.</p></div>")
    return "".join(out)


def section(client, query, terms, registry_client, limit=None):
    """The HTML for one run. A failure is shown in place; it never hides PubMed results."""
    dated = ("" if not limit else
             f"<p class='card warn'><b>Your strategy has a date limit</b> ({escape(limit[0])} to "
             f"{escape(limit[1])}); the registry search has none. Papers outside it show as not "
             "retrieved.</p>")
    try:
        found = registry_client.search(**terms)
    except (registry.RegistryError, ValueError) as error:
        return ("<h2>Trials: PubMed and ClinicalTrials.gov together</h2><p class='card bad'><b>"
                f"ClinicalTrials.gov was not searched.</b> {escape(str(error))}</p>")
    try:
        linked = studies.link(client, query, found["trials"])
    except eutils.PubMedError as error:
        items = "".join(f"<li>{_trial_link(t['nct'])} {escape(t['title'])}</li>"
                        for t in found["trials"])
        return ("<h2>Trials from ClinicalTrials.gov, not linked to PubMed</h2><p class='card bad'>"
                f"<b>Linking did not finish.</b> {escape(str(error))}</p><div class='card'>"
                f"<p>{len(found['trials'])} of {found['total']} trials</p><ul>{items}</ul></div>")
    return render(found, linked).replace("</h2>", f"</h2>{dated}", 1)
