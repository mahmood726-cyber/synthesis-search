"""One list of trials from the sources a user chose: a ClinicalTrials.gov search, an ISRCTN
search and WHO ICTRP exports.

Records are one trial only on recorded register numbers (ictrp.joined). Papers are
linked only on a trial number the PubMed record carries, or a PubMed ID the
ClinicalTrials.gov entry lists as a results or automatically linked paper.
"""
import datetime as dt
import re
from html import escape

from . import ctis, downloads, euctr, eutils, ictrp, ictrp_view, isrctn, registry, studies

CTGOV, WHO, ISRCTN, CTIS, EUCTR = ("ClinicalTrials.gov search", ictrp.WHO_ICTRP, isrctn.SOURCE,
                                  ctis.SOURCE, euctr.SOURCE)
ROWS_SHOWN = ictrp_view.ROWS_SHOWN
LIVE = {  # what each live register is, how many trials are taken, in what order
    "isrctn": ("ISRCTN", "ISRCTN public XML API", isrctn.LIMIT,
               "the register's own order, not documented"),
    "ctis": ("EU CTIS", "the public search used by the CTIS website (not documented by EMA)",
             ctis.LIMIT, "most recently decided first"),
    "euctr": ("The EU Clinical Trials Register", "the register's public search page (HTML)",
              euctr.LIMIT, "the register's own order, not documented"),
}


def _coarse(status):
    """A status as one of a few classes, so "Completed" and "Ended" are not called different;
    "" when it cannot be compared (a mix of countries)."""
    s = re.sub(r"\s*\(\d+\)$", "", status.strip().lower())
    if ";" in s:
        return ""
    for words, name in ((("complet", "ended", "closed", "terminated", "stopped", "prematurely"),
                         "ended"),
                        (("ongoing", "recruiting", "authorised", "active", "open"), "open"),
                        (("withdrawn",), "withdrawn")):
        if s.startswith(words):
            return name
    return s


def _sent_text(sent):
    if not isinstance(sent, dict):
        return str(sent)
    for key in ("query", "q"):
        if key in sent:
            return str(sent[key])
    if "searches" in sent:
        return " | ".join(_sent_text(s) for s in sent["searches"])
    return "; ".join(f"{k}: {v}" for k, v in sent.items())
GROUPS = (
    ("not_retrieved", "Papers linked to these trials that your PubMed search did not return",
     "warn", True),
    ("retrieved", "A linked paper is in your PubMed results", "good", False),
    ("no_paper", "No PubMed record carries this trial's number (this does not mean "
                 "unpublished)", "warn", False),
)


def records(ctgov, who, stamp="", others=()):
    """All sources in one shape. stamp: ClinicalTrials.gov's data time, if known; others:
    records already in this shape (the ISRCTN search)."""
    out = [{"id": t["nct"], "register": "ClinicalTrials.gov", "title": t["title"],
            "url": registry.SITE + t["nct"], "registered": "", "processed": stamp,
            "status": t["status"].replace("_", " ").lower(), "has_results": t["has_results"],
            "other_ids": [], "references": t["references"], "source": CTGOV} for t in ctgov]
    out += [dict(t, references=[], source=WHO) for t in who]
    return out + [dict(t) for t in others]


def build(client, query, ctgov, who, stamp="", others=()):
    """{trials: [...], papers: {pmid: ...}, groups}. query: the PubMed search."""
    everything = records(ctgov, who, stamp, others)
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
    return {"trials": trials, "papers": papers, "unsearched": ictrp.unsearchable(everything)}


def _numbers(group):
    """Every record of the trial: its number, and for each source that holds it the
    register, status and dates that source gave.

    A number held by two sources is one entry with a line per source, so a date is never
    credited to the wrong one. Copies with other numbers (country copies, a withdrawn one)
    each have an entry of their own.
    """
    seen = {}
    for record in group:
        seen.setdefault(record["id"], {}).setdefault(record["source"], record)
    lines = []
    for by_source in seen.values():
        first = next(iter(by_source.values()))
        name = escape(first["id"])
        if first["url"]:
            name = f"<a href='{escape(first['url'])}' rel='noopener noreferrer'>{name}</a>"
        tags = " ".join(f"<span class='tag'>{escape(s)}</span>" for s in by_source)
        detail = []
        for source, record in by_source.items():
            status = escape(record["status"] or "status not given")
            if "withdrawn" in record["status"].lower():
                status = f"<b class='bad'>{status}</b>"
            facts = [escape(record["register"]), status]
            if record["registered"]:
                facts.append("registered " + escape(record["registered"]))
            if record["processed"]:
                facts.append(("processed by WHO ICTRP " if source == WHO else "data of ")
                             + escape(record["processed"]))
            if record.get("accessed"):
                facts.append("read from the register on " + escape(record["accessed"]))
            if record.get("ends"):
                facts.append("planned end " + escape(record["ends"]))
            posted = " <b>results posted</b>" if record["has_results"] else ""
            label = f"{escape(source)}: " if len(by_source) > 1 else ""
            detail.append(f"<span class='mut'>{label}{' · '.join(facts)}</span>{posted}")
        lines.append(f"{name} {tags}<br>" + "<br>".join(detail))
    if len({_coarse(r["status"]) for r in group if _coarse(r["status"])}) > 1:
        lines.append("<span class='tag bad'>statuses differ between these records</span>")
    return "<br>".join(lines)


def _row(trial, papers):
    titles = list(dict.fromkeys(r["title"] for r in trial["records"] if r["title"]))
    title = escape(titles[0]) if titles else "Untitled"
    if len(titles) > 1:
        title += "".join(f"<br><span class='mut'>also titled: {escape(t)}</span>"
                         for t in titles[1:])
    if trial["why"]:
        title += (f"<br><span class='mut'>Joined because {escape('; '.join(trial['why']))} "
                  "(the other ID is free text the register holds; it may name a parent or "
                  "follow-on study)</span>")
    related = sorted({i for r in trial["records"] for i in r.get("related", ())})
    if related:
        title += ("<br><span class='mut'>Related, not joined (another number of a register "
                  f"already in this trial): {escape(', '.join(related))}</span>")
    shown = []
    for pmid in trial["papers"][:ictrp_view.PAPERS]:
        paper = papers.get(pmid, {})
        state = ("<span class='tag good'>in your search</span>" if pmid in trial["retrieved"]
                 else "<span class='tag warn'>not in your search</span>")
        link = ictrp_view.paper_link(
            {"pmid": pmid, "title": paper.get("title", ""), "year": paper.get("year", "")})
        because = escape("; ".join(sorted(trial["evidence"][pmid])))
        shown.append(f"{state} {link}<br><span class='mut'>{because}</span>")
    if len(trial["papers"]) > ictrp_view.PAPERS:
        shown.append(f"and {len(trial['papers']) - ictrp_view.PAPERS} more")
    none = "<span class='mut'>no PubMed record carries this number</span>"
    return (f"<tr><td data-l='Trial numbers'>{_numbers(trial['records'])}</td>"
            f"<td data-l='Title'>{title}</td>"
            f"<td data-l='PubMed papers'>{'<br>'.join(shown) or none}</td></tr>")


def _table(trials, papers):
    more = (f"<p class='mut'>{len(trials) - ROWS_SHOWN:,} more trials are not shown; the "
            "downloads and the receipt list them all.</p>" if len(trials) > ROWS_SHOWN else "")
    return ("<div style='overflow-x:auto'><table class='stack'><tr><th>Trial numbers</th><th>Title</th>"
            "<th>PubMed papers</th></tr>"
            + "".join(_row(t, papers) for t in trials[:ROWS_SHOWN]) + f"</table></div>{more}")


def _plural(n, word):
    return f"{n:,} {word}" + ("" if n == 1 else "s")


def _live(label, found_client, terms, notes, keep, key, error_type):
    """Search one live registry with the boxes; its trials, or [] with a note on failure."""
    if not (found_client and terms):
        return []
    try:
        found = found_client.search(**terms)
    except (error_type, ValueError) as error:
        notes.append(f"<b>{label} is not in this list.</b> {escape(str(error))}")
        if keep is not None:
            keep[key + "_error"] = str(error)
        return []
    except Exception as error:  # a fault of ours or a reply no one planned for: say it here
        message = f"the search failed unexpectedly ({type(error).__name__})"
        notes.append(f"<b>{label} is not in this list.</b> {escape(message)}")
        if keep is not None:
            keep[key + "_error"] = message
        return []
    taken = found["trials"]
    if keep is not None:
        _, interface, limit, order = LIVE[key]
        keep[key] = {"sent": found["sent"], "retrieved": found["data_timestamp"],
                     "trials_taken": len(taken), "trials_reported": found["total"],
                     "limit_per_search": limit, "order": order, "interface": interface}
    if found["total"] > len(taken):
        notes.append(f"<b>Incomplete:</b> {label} reports at least {found['total']:,} trials and "
                     f"only {len(taken):,} were taken (it takes the first {LIVE[key][2]:,} of "
                     f"each search, {LIVE[key][3]}). Narrow the search; the first ones are not "
                     "necessarily the best.")
    return taken


def section(client, query, name, export, terms, registry_client, limit=None, keep=None,
            isrctn_client=None, ctis_client=None, euctr_client=None):
    """The HTML for one run. A failure is shown in place; it never hides PubMed results.

    export: a parsed WHO export (or several combined), or None. isrctn_client: searches
    ISRCTN with the same boxes. keep: a dict that receives what the receipt needs.
    """
    if keep is None:
        keep = {}
    chosen = [s for s, on in (("ClinicalTrials.gov", bool(terms)),
                              ("ISRCTN", bool(isrctn_client and terms)),
                              ("EU CTIS", bool(ctis_client and terms)),
                              ("the EU Clinical Trials Register", bool(euctr_client and terms)),
                              ("WHO ICTRP files", export is not None)) if on]
    head = ("<h2>One list of trials from " + (", ".join(chosen) or "the sources you chose")
            + "</h2><p class='mut'>A trial found in several sources is counted once, matched on "
            "its registered trial numbers and never on titles.</p>"
            "<p class='card warn'><b>Warning:</b> this is <b>not a "
            "systematic search of all registers.</b> A WHO file holds what the WHO portal's own "
            "search returned; the register-search parts what your words asked "
            "for. None was chosen by your PubMed strategy.</p>")
    notes, ctgov, stamp, others = [], [], "", []
    ct_total = None
    if limit:
        notes.append(f"<b>Your strategy has a date limit</b> ({escape(limit[0])} to "
                     f"{escape(limit[1])}); the registry sources have none. Papers outside it "
                     "show as not in your search.")
    if terms:
        try:
            found = registry_client.search(**terms)
            ctgov, stamp = found["trials"], found["data_timestamp"]
            ct_total = found["total"]
            if found["total"] > len(ctgov):
                notes.append(f"<b>Incomplete:</b> ClinicalTrials.gov reports {found['total']:,} "
                             f"trials and only the first {len(ctgov):,} were taken. Narrow the "
                             "search.")
        except (registry.RegistryError, ValueError) as error:
            notes.append(f"<b>ClinicalTrials.gov is not in this list.</b> {escape(str(error))}")
            if keep is not None:
                keep["ctgov_error"] = str(error)
    others = _live("ISRCTN", isrctn_client, terms, notes, keep, "isrctn", isrctn.IsrctnError)
    others += _live("CTIS", ctis_client, terms, notes, keep, "ctis", ctis.CtisError)
    others += _live("The EU Clinical Trials Register", euctr_client, terms, notes, keep, "euctr",
                    euctr.EuctrError)
    who_trials = export["trials"] if export is not None else []
    notes_html = "".join(f"<p class='card warn'>{n}</p>" for n in notes)
    if export is not None:
        notes_html += ictrp_view.stale(export) + ictrp_view.file_notes(export)
    try:
        built = build(client, query, ctgov, who_trials, stamp, others)
    except eutils.PubMedError as error:
        return (f"{head}{notes_html}<p class='card bad'><b>The list was not built.</b> "
                f"{escape(str(error))} A WHO file can be read without PubMed on the "
                "<a href='/who'>WHO trial registers</a> page.</p>")
    trials = built["trials"]
    if keep is not None:
        keep["trials"] = trials
    if built["unsearched"]:
        notes_html += ("<p class='card warn'>Not looked up in PubMed, because the number "
                       "cannot be searched: " + escape(", ".join(built["unsearched"][:20]))
                       + ("" if len(built["unsearched"]) <= 20 else " and more")
                       + ". Their papers are unknown, not absent.</p>")
    count = lambda source: sum(any(r["source"] == source for r in t["records"]) for t in trials)  # noqa: E731
    def of(key, label, source):
        got = keep.get(key)
        if got and got["trials_reported"] > got["trials_taken"]:
            label += f" (first {got['trials_taken']:,} of {got['trials_reported']:,})"
        return (label, count(source))

    tiles = [("Trials", len(trials))]
    if terms:
        tiles.append(("From the ClinicalTrials.gov search"
                      + (f" (first {len(ctgov):,} of {ct_total:,})"
                         if ct_total and ct_total > len(ctgov) else ""), count(CTGOV)))
    if isrctn_client and terms:
        tiles.append(of("isrctn", "From the ISRCTN search", ISRCTN))
    if ctis_client and terms:
        tiles.append(of("ctis", "From the CTIS search", CTIS))
    if euctr_client and terms:
        tiles.append(of("euctr", "From the EU register search", EUCTR))
    if export is not None:
        tiles.append(("From the WHO files", count(WHO)))
    tiles.append(("In more than one source",
                  sum(len({r["source"] for r in t["records"]}) > 1 for t in trials)))
    html = head + notes_html + "<div class='tiles'>" + "".join(
        f"<div class='tile'><span class='mut'>{escape(t)}</span><b>{n:,}</b></div>"
        for t, n in tiles) + "</div>"
    day = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d")
    sent = []
    if terms:
        names = {"other": "words", "condition": "condition", "intervention": "treatment"}
        given = "; ".join(f"{names.get(k, k)}: {v.strip()}" for k, v in terms.items() if v.strip())
        got = (f"taken {len(ctgov):,} of {ct_total:,} reported (limit {registry.LIMIT:,})"
               if ct_total is not None else "not searched: see above")
        sent.append(f"<li><b>ClinicalTrials.gov</b> (its API): your words, {escape(given)}; "
                    f"{got}.</li>")
    for key in ("isrctn", "ctis", "euctr"):
        got = keep.get(key)
        if got:
            name, interface, limit, order = LIVE[key]
            sent.append(
                f"<li><b>{escape(name)}</b> ({escape(interface)}): sent "
                f"<code>{escape(_sent_text(got['sent']))}</code>; taken {got['trials_taken']:,} "
                f"of {got['trials_reported']:,} reported (limit {limit:,} per search; "
                f"{escape(order)}); read {escape(got['retrieved'])}.</li>")
    if sent:
        html += ("<details class='card' open><summary>What was sent to each register</summary>"
                 "<ul>" + "".join(sent) + "</ul><p class='mut'>The same words go to each "
                 "register in its own syntax; an OR becomes separate searches whose trials are "
                 "joined. A register may still return different trials from the same words "
                 "on its own website.</p></details>")
    html += downloads.merged_files(trials, built["papers"], day, coverage=[
        re.sub(r"<[^>]+>", "", s).replace("&amp;", "&") for s in sent] + [
        re.sub(r"<[^>]+>", "", n) for n in notes if "Incomplete" in n or "not in this list" in n])
    for key, title, tone, open_ in GROUPS:
        chosen_trials = [t for t in trials if t["group"] == key]
        html += (f"<details class='card'{' open' if open_ else ''}><summary class='{tone}'>"
                 f"{escape(title)} ({len(chosen_trials)})</summary>"
                 + ("<p class='mut'>This is normal when a register search is wider than your "
                    "review question: skim the titles, because a trial may simply be off-topic."
                    "</p>" if key == "not_retrieved" and chosen_trials else "")
                 + f"{_table(chosen_trials, built['papers']) if chosen_trials else '<p>None.</p>'}"
                 "</details>")
    sources = []
    if export is not None:
        sources.append(f"WHO files: {escape(name)}, source WHO ICTRP, exported "
                       f"{escape(export['exported'] or 'on an unread date')}; not for marketing "
                       "or commercial use")
    if any(o["source"] == ISRCTN for o in others):
        sources.append("ISRCTN: records from the ISRCTN registry (isrctn.com), searched through "
                       "its public API at the time of this run and not stored; each number "
                       "links back to its record")
    if any(o["source"] == EUCTR for o in others):
        sources.append("EU Clinical Trials Register (clinicaltrialsregister.eu), accessed "
                       + dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d")
                       + ": read from the public search page its website serves, which has no "
                       "programming interface, at the time of this run and not stored; each "
                       "number links back to its record")
    if any(o["source"] == CTIS for o in others):
        sources.append("CTIS: records from the EU Clinical Trials Information System "
                       "(euclinicaltrials.eu), searched through the public search its website "
                       "uses, which EMA does not document, at the time of this run and not "
                       "stored; each number links back to its record")
    total = len(ctgov) + len(who_trials) + len(others)
    return html + (
        f"<p class='card mut'>{_plural(total, 'record')} became {_plural(len(trials), 'trial')}. "
        "Records are joined only on recorded register numbers, never on titles, sizes or "
        "sponsors, and never two numbers of one register, so a trial registered twice without "
        "a cross-reference is listed twice. " + ". ".join(sources) + ".</p>")
