"""The saved coverage measurement (scripts/coverage.py) as a page section."""
import json
from html import escape

LABELS = {"both": "Both PubMed and Europe PMC", "only_pubmed": "Only PubMed",
          "only_europepmc": "Only Europe PMC (what it adds)",
          "neither": "Neither (needs another source, or the match failed)"}
HEADING = "<h2>What each source holds</h2>"


def _bars(totals):
    n, cells = totals["studies"], totals["cells"]
    out = ["<div class='card'>"]
    for name, label in LABELS.items():
        share = cells[name] / n if n else 0
        out.append(f"<div class='row'><div>{label}</div><div class='track'><div class='fill' "
                   f"style='width:{share * 100:.1f}%'></div></div><div class='n'>"
                   f"{cells[name]:,} ({share:.1%})</div></div>")
    return "".join(out) + "</div>"


def _health(data):
    classes = data.get("by_class")
    if not classes:
        return ""
    health = classes["health"]
    return (f"<h3>Health reviews only</h3><p class='mut'>{health['reviews']} reviews, "
            f"{health['studies']:,} included studies. {classes['not']['reviews']} reviews classed "
            f"as not health and {classes['unclear']['reviews']} unclear are left out. Classed "
            "after the first results, from titles only, by a separate AI agent.</p>"
            + _bars(health))


def gaps(path):
    """The saved look at the studies in neither source (scripts/gaps.py)."""
    try:
        summary = json.loads(path.read_text(encoding="utf-8"))["summary"]
        rows = [("Different studies in neither source", summary["studies"]),
                ("Present after all, found by title", summary["present_after_all"]),
                ("Still not found", summary["still_not_found"]),
                ("of these, unknown to Crossref", summary["no_crossref_record"])]
        kinds = [(f"Crossref type: {name}", n) for name, n in summary["types"]]
        journals = [(name, n) for name, n in summary["journals"][:5]]
        tables = "".join(
            f"<div class='card scroll'><table><tr><th>{title}</th><th class='n'>Studies</th></tr>"
            + "".join(f"<tr><td>{escape(str(name))}</td><td class='n'>{int(n)}</td></tr>"
                      for name, n in pairs) + "</table></div>"
            for title, pairs in (("Health reviews", rows), ("Kind", kinds),
                                 ("Where most were published", journals)))
    except (OSError, ValueError, KeyError, TypeError):
        return ""
    return ("<h3>What is missing</h3>" + tables
            + "<p class='mut'>Crossref's type does not separate conference abstracts from "
              "journal articles. A different or translated title would hide a study that a "
              "source does hold.</p>")


def render(path):
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        totals = data["totals"]
        n, check = totals["studies"], totals["check"]
        out = [HEADING]
        if not data["complete"]:
            out.append(f"<p class='card bad'><b>Incomplete run:</b> {data['not_finished']} "
                       "review(s) are missing.</p>")
        out.append(_health(data))
        out.append(f"<h3>All reviews</h3><p class='mut'>{totals['reviews']} systematic reviews, "
                   f"{n:,} studies they included. <b>All subjects, not only health.</b> Run "
                   f"{escape(data['run_at'])}.</p>{_bars(totals)}")
        recovery = (f"Looking up by DOI alone recovered {check['pubmed'] / check['studies']:.1%} "
                    f"in PubMed and {check['europepmc'] / check['studies']:.1%} in Europe PMC of "
                    f"{check['studies']:,} studies known to be there."
                    if check["studies"] else "The matching could not be checked.")
        out.append("<div class='card warn'><b>What this cannot show.</b> It shows whether "
                   "a source holds a study, not whether your search would find it. "
                   f"{totals['rows_without_identifier']:,} included rows had no identifier and "
                   f"are left out, which probably flatters both sources. {recovery}</div>")
    except (OSError, ValueError, KeyError, TypeError):
        return (f"{HEADING}<p class='card'>Not measured yet. Run "
                "<code>python scripts/coverage.py</code>.</p>")
    return "".join(out)
