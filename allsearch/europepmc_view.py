"""The Europe PMC part of a results page: what it returns beside the PubMed search."""
import datetime as dt
from html import escape
from urllib.parse import quote

from . import eutils, europepmc, report

SAMPLE = 100  # Europe PMC records compared
GROUPS = (
    ("outside", "No PubMed ID (preprints and other material)", "bad", True,
     "These cannot appear in a PubMed search."),
    ("missed", "In PubMed, but not retrieved by your PubMed search", "warn", False,
     "Your strategy may exclude them for good reason, or may miss them."),
    ("both", "Also retrieved by your PubMed search", "good", False, ""),
)


def _item(record):
    url = europepmc.SITE + quote(record["source"], safe="") + "/" + quote(record["id"], safe="")
    return (f"<li>{escape(record['title'] or 'Title unavailable')} "
            f"<span class='mut'>{escape(record['year'])} · {escape(record['source'])}</span> "
            f"<a href='{escape(url)}' rel='noopener noreferrer'>open</a></li>")


def split(found, inside):
    groups = {"outside": [], "missed": [], "both": []}
    for record in found["results"]:
        name = ("outside" if not record["pmid"] else
                "both" if record["pmid"] in inside else "missed")
        groups[name].append(record)
    return groups


def section(client, query, words, other, limit=None):
    """The HTML for one run. A failure is shown in place; it never hides other results."""
    heading = "<h2>Europe PMC beside your PubMed search</h2>"
    sent, dated = words, ""
    if limit:
        # Without this, recent records look "not retrieved" only because of their date.
        start, end = (d.replace("/", "-") for d in limit)
        sent = f"({words}) AND (FIRST_PDATE:[{start} TO {end}])"
        dated = (f"<p class='card warn'><b>Same dates as your strategy:</b> Europe PMC was "
                 f"limited to first publication from {escape(start)} to {escape(end)}. Your "
                 "strategy limits a PubMed date, so records near the ends may differ.</p>")
    try:
        found = other.search(sent, size=SAMPLE)
        inside = client.matching(query, [r["pmid"] for r in found["results"]
                                         if r["pmid"].isdecimal()])
    except (europepmc.EuropePMCError, eutils.PubMedError, ValueError) as error:
        return (f"{heading}<p class='card bad'><b>Europe PMC was not compared.</b> "
                f"{escape(str(error))}</p>")
    groups = split(found, inside)
    shown = len(found["results"])
    when = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    note = (f"<p class='card warn'><b>A sample only:</b> the first {shown:,} of "
            f"{found['total']:,} Europe PMC records were compared.</p>"
            if found["total"] > shown else "")
    out = [heading, dated, note, "<div class='tiles'>",
           f"<div class='tile'><span class='mut'>Europe PMC records</span><b>{found['total']:,}"
           "</b></div>"]
    out += [f"<div class='tile'><span class='mut'>{escape(title)}</span><b>{len(groups[key])}</b>"
            f"<span class='mut'>of {shown} compared</span></div>"
            for key, title, *_ in GROUPS]
    out.append("</div>")
    for key, title, tone, open_, meaning in GROUPS:
        items = "".join(_item(r) for r in groups[key])
        out.append(f"<details class='card'{' open' if open_ and items else ''}><summary "
                   f"class='{tone}'>{escape(title)} ({len(groups[key])})</summary>"
                   f"<p class='mut'>{meaning}</p><ul>{items or '<li>None.</li>'}</ul></details>")
    out.append(f"<div class='card'><p><b>Europe PMC receipt.</b> Sent: <code>"
               f"{report._short(sent)}</code> (synonyms on)</p><p class='mut'>Retrieved {when} "
               "from Europe PMC. Whether any record is relevant has not been judged.</p></div>")
    return "".join(out)
