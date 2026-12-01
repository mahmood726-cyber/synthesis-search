"""One list of trials from a ClinicalTrials.gov search and a WHO ICTRP export.

Records are one trial only on recorded register numbers (ictrp.joined). Papers are
linked only on a trial number the PubMed record carries, or a PubMed ID the
ClinicalTrials.gov entry lists as a results or automatically linked paper.
"""
from html import escape

from . import eutils, ictrp, ictrp_view, registry, studies

CTGOV, WHO = "ClinicalTrials.gov search", "WHO export"
GROUPS = (
    ("not_retrieved", "A linked paper was not retrieved by your PubMed search", "bad", True),
    ("retrieved", "Linked paper retrieved by your PubMed search", "good", False),
    ("no_paper", "No linked paper found (this does not mean unpublished)", "warn", False),
)


def records(ctgov, who):
    """Both sources in one shape."""
    out = [{"id": t["nct"], "register": "ClinicalTrials.gov", "title": t["title"],
            "url": registry.SITE + t["nct"],
            "status": t["status"].replace("_", " ").lower(), "has_results": t["has_results"],
            "other_ids": [], "references": t["references"], "source": CTGOV} for t in ctgov]
    return out + [dict(t, references=[], source=WHO) for t in who]


def build(client, query, ctgov, who):
    """{trials: [...], papers: {pmid: ...}, groups}. query: the PubMed search."""
    everything = records(ctgov, who)
    carried = ictrp.papers(client, everything)
    papers = {p["pmid"]: p for found in carried.values() for p in found}
    trials = []
    for group, why in ictrp.joined(everything):
        linked, results = {}, set()  # PubMed ID: why it is linked
        for record in group:
            for paper in carried.get(record["id"], ()):
                linked.setdefault(paper["pmid"], set()).add(studies.CARRIED)
            for pmid, kind in record["references"]:
                if kind in studies.EVIDENCE:
                    linked.setdefault(pmid, set()).add(studies.EVIDENCE[kind])
                    if kind == "RESULT":
                        results.add(pmid)
        trials.append({"records": group, "why": why, "evidence": linked, "results": results,
                       "papers": sorted(linked, key=int, reverse=True)})
    wanted = sorted({p for t in trials for p in t["papers"]}, key=int)
    inside = client.matching(query, wanted)
    missing = [p for p in wanted if p not in papers]
    if missing:
        papers.update(client.describe(missing))
    for trial in trials:
        found = set(trial["papers"]) & inside
        trial["retrieved"] = found
        # As in the registry grouping: missing every results paper counts as missed.
        missed = bool(trial["results"]) and not trial["results"] & found
        trial["group"] = ("no_paper" if not trial["papers"] else
                          "not_retrieved" if missed or not found else "retrieved")
    return {"trials": trials, "papers": papers}


def _numbers(group):
    """Each number once, with the sources that gave it."""
    seen = {}
    for record in group:
        entry = seen.setdefault(ictrp.key(record["id"]), {"record": record, "sources": []})
        if record["source"] not in entry["sources"]:
            entry["sources"].append(record["source"])
    out = []
    for entry in seen.values():
        record = entry["record"]
        name = escape(record["id"])
        if record["url"]:
            name = f"<a href='{escape(record['url'])}' rel='noopener noreferrer'>{name}</a>"
        tags = " ".join(f"<span class='tag'>{escape(s)}</span>" for s in entry["sources"])
        posted = " <b>results posted</b>" if record["has_results"] else ""
        out.append(f"{name} {tags}<br><span class='mut'>{escape(record['status'])}</span>{posted}")
    return "<br>".join(out)


def _row(trial, papers):
    titles = list(dict.fromkeys(r["title"] for r in trial["records"] if r["title"]))
    title = escape(titles[0]) if titles else "Untitled"
    if len(titles) > 1:
        title += "".join(f"<br><span class='mut'>also titled: {escape(t)}</span>"
                         for t in titles[1:])
    if trial["why"]:
        title += (f"<br><span class='mut'>Joined because {escape('; '.join(trial['why']))}"
                  "</span>")
    shown = []
    for pmid in trial["papers"][:ictrp_view.PAPERS]:
        paper = papers.get(pmid, {})
        state = ("<span class='tag good'>in your search</span>" if pmid in trial["retrieved"]
                 else "<span class='tag bad'>not in your search</span>")
        link = ictrp_view.paper_link(
            {"pmid": pmid, "title": paper.get("title", ""), "year": paper.get("year", "")})
        because = escape("; ".join(sorted(trial["evidence"][pmid])))
        shown.append(f"{state} {link}<br><span class='mut'>{because}</span>")
    if len(trial["papers"]) > ictrp_view.PAPERS:
        shown.append(f"and {len(trial['papers']) - ictrp_view.PAPERS} more")
    return (f"<tr><td>{_numbers(trial['records'])}</td><td>{title}</td>"
            f"<td>{'<br>'.join(shown) or '<span class=mut>none found</span>'}</td></tr>")


def _table(trials, papers):
    return ("<div style='overflow-x:auto'><table><tr><th>Trial numbers</th><th>Title</th>"
            "<th>PubMed papers</th></tr>" + "".join(_row(t, papers) for t in trials)
            + "</table></div>")


def section(client, query, name, export, terms, registry_client, limit=None, keep=None):
    """The HTML for one run. A failure is shown in place; it never hides PubMed results.

    keep: a dict that receives the merged trials, for the receipt.
    """
    head = "<h2>One list of trials: all registry sources</h2>"
    notes, ctgov = [], []
    if limit:
        notes.append(f"<b>Your strategy has a date limit</b> ({escape(limit[0])} to "
                     f"{escape(limit[1])}); the registry sources have none. Papers outside it "
                     "show as not retrieved.")
    if terms:
        try:
            found = registry_client.search(**terms)
            ctgov = found["trials"]
            if found["total"] > len(ctgov):
                notes.append(f"<b>Incomplete:</b> ClinicalTrials.gov reports {found['total']:,} "
                             f"trials and only the first {len(ctgov):,} were taken.")
        except (registry.RegistryError, ValueError) as error:
            notes.append(f"<b>ClinicalTrials.gov is not in this list.</b> {escape(str(error))}")
    notes_html = "".join(f"<p class='card warn'>{n}</p>" for n in notes)
    notes_html += ictrp_view.stale(export)
    try:
        built = build(client, query, ctgov, export["trials"])
    except eutils.PubMedError as error:
        return (f"{head}{notes_html}<p class='card bad'><b>The list was not built.</b> "
                f"{escape(str(error))} The WHO file can be read without PubMed on the "
                "<a href='/who'>WHO trial registers</a> page.</p>")
    trials = built["trials"]
    if keep is not None:
        keep["trials"] = trials
    from_ct = sum(any(r["source"] == CTGOV for r in t["records"]) for t in trials)
    from_who = sum(any(r["source"] == WHO for r in t["records"]) for t in trials)
    both = from_ct + from_who - len(trials)
    tiles = [("Trials", len(trials)), ("From the ClinicalTrials.gov search", from_ct),
             ("From the WHO export", from_who), ("In both", both)]
    html = head + notes_html + "<div class='tiles'>" + "".join(
        f"<div class='tile'><span class='mut'>{escape(t)}</span><b>{n:,}</b></div>"
        for t, n in tiles) + "</div>"
    for key, title, tone, open_ in GROUPS:
        chosen = [t for t in trials if t["group"] == key]
        html += (f"<details class='card'{' open' if open_ else ''}><summary class='{tone}'>"
                 f"{escape(title)} ({len(chosen)})</summary>"
                 f"{_table(chosen, built['papers']) if chosen else '<p>None.</p>'}</details>")
    return html + (
        f"<p class='card mut'>{len(ctgov) + len(export['trials']):,} records became "
        f"{len(trials):,} trials. Records are joined only on recorded register numbers, never "
        "on titles, so a trial registered twice without a cross-reference is listed twice. A "
        "listed number can also belong to a parent or follow-on study: check joined rows. "
        f"WHO file: {escape(name)}, source WHO ICTRP, exported "
        f"{escape(export['exported'] or 'on an unread date')}; not for marketing or commercial "
        "use. The WHO portal's own search chose those records, not your strategy.</p>")
