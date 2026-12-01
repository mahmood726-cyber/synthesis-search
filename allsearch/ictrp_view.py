"""The WHO page: how to export from ICTRP, the files waiting, and the trials in one."""
from html import escape

from . import eutils, ictrp, receipt

PUBMED = "https://pubmed.ncbi.nlm.nih.gov/"
PAPERS = 5  # shown per trial; the rest are counted


def files(folder):
    """The exports in a folder, newest first."""
    try:
        found = [p for p in folder.glob(ictrp.PATTERN) if p.is_file()]
        return sorted(found, key=lambda p: p.stat().st_mtime, reverse=True)
    except OSError:
        return []


DROP = ("<label for='upload'>Or drag an export file onto this box</label>"
        "<input id='upload' class='drop' type='file' name='upload' accept='.xml,text/xml'>")


def start(exports):
    """exports: [(value, label)] of the files that can be opened, newest first."""
    options = "".join(
        f"<label class='check'><input type='radio' name='file' value='{escape(value)}'"
        f"{' checked' if n == 0 else ''}>{escape(label)}"
        f"{' (newest)' if n == 0 else ''}</label>" for n, (value, label) in enumerate(exports[:10]))
    waiting = (f"{options}<p class='mut'>Choose a file above, or drop another below.</p>"
               if exports else
               "<p><b>No export found yet</b> in your Downloads folder. Do the three steps, "
               "then <a href='/who'>look again</a>, or drop a file below.</p>")
    chooser = ("<form method='post' action='/who' enctype='multipart/form-data'>"
               f"{waiting}{DROP}"
               "<label class='check'><input type='checkbox' name='link' value='1' checked>"
               "Find published papers in PubMed (sends the trial numbers to NCBI)</label>"
               "<button>Show these trials</button></form>")
    return ("<h2>WHO trial registers (ChiCTR, ISRCTN, EU and others)</h2><div class='card'>"
            "<p>WHO ICTRP gathers trial registers from many countries. It has no free "
            "automatic link, so you export a file and AllSearch reads it.</p><ol>"
            f"<li><a href='{ictrp.SITE}' target='_blank' rel='noopener noreferrer'>Open the WHO "
            "ICTRP search</a> and search with a few words, for example "
            "<i>dapagliflozin AND atrial fibrillation</i>. This is not your Ovid strategy.</li>"
            "<li>Press <b>Export results to XML</b>, read WHO's terms, press <b>I agree</b> if "
            "you accept them, then <b>Export all trials to XML</b>.</li>"
            "<li>Come back here and <a href='/who'>reload</a>. The file is picked up from your "
            f"Downloads folder.</li></ol></div><div class='card'>{chooser}</div>")


def paper_link(paper):
    return (f"<a href='{PUBMED}{escape(paper['pmid'])}/' rel='noopener noreferrer' "
            f"title='{escape(paper['title'])}'>{escape(paper['pmid'])}</a> "
            f"({escape(paper['year'])})")


def _row(trial, linked):
    number = escape(trial["id"])
    if trial["url"]:
        number = (f"<a href='{escape(trial['url'])}' rel='noopener noreferrer'>{number}</a>")
    if trial["same_as"]:
        number += f"<br><span class='mut'>also {escape(', '.join(trial['same_as']))}</span>"
    cells = [number, escape(trial["title"]),
             escape(trial["status"]) + ("<br><b>results posted</b>" if trial["has_results"]
                                        else ""),
             escape(trial["registered"]), escape(trial["size"]), escape(trial["processed"])]
    if linked is not None:
        found = linked.get(trial["id"], [])
        shown = "<br>".join(paper_link(p) for p in found[:PAPERS])
        if len(found) > PAPERS:
            shown += f"<br>and {len(found) - PAPERS} more"
        cells.append(shown or "<span class='mut'>none found</span>")
    return "<tr>" + "".join(f"<td>{c}</td>" for c in cells) + "</tr>"


def stale(export):
    """A warning if the export is old or its date cannot be read, else nothing."""
    days = ictrp.age(export["exported"])
    if days is None:
        return "<p class='card bad'><b>The export date could not be read.</b></p>"
    if days > ictrp.STALE_DAYS:
        return (f"<p class='card bad'><b>This export is {days} days old.</b> WHO updates "
                "ICTRP weekly: export it again.</p>")
    return ""


def results(export, name, client=None):
    """The trials of one export, by register. client: a PubMed client, to link papers."""
    trials, linked, note = export["trials"], None, ""
    if client is not None:
        try:
            linked = ictrp.papers(client, trials)
        except eutils.PubMedError as error:
            note = f"<p class='card bad'><b>Papers were not looked up.</b> {escape(str(error))}</p>"
    groups = {}
    for trial in trials:
        groups.setdefault(trial["register"], []).append(trial)
    ordered = sorted(groups.items(), key=lambda g: (-len(g[1]), g[0]))
    counts = ", ".join(f"{escape(r)} {len(t)}" for r, t in ordered)
    head = ["Trial number", "Title", "Status", "Registered", "Target size", "Processed by WHO"]
    if linked is not None:
        head.append("PubMed papers with this number")
    tables = "".join(
        f"<h3>{escape(register)} ({len(group)})</h3><div style='overflow-x:auto'><table><tr>"
        + "".join(f"<th>{h}</th>" for h in head) + "</tr>"
        + "".join(_row(t, linked) for t in group) + "</table></div>"
        for register, group in ordered)
    papers = ""
    if linked is not None:
        papers = (f"<p>{sum(bool(v) for v in linked.values())} of {len(trials)} records have a "
                  "paper in PubMed carrying their number. <b>None found does not mean "
                  "unpublished</b>: many papers carry no number.</p>")
    kept = receipt.build(who=(name, export), trials=None)
    kept["trials"] = [{"numbers": [{"id": t["id"], "register": t["register"],
                                    "source": "WHO export"}],
                       "joined_because": t["same_as"] and [f"names {', '.join(t['same_as'])}"],
                       "papers": [{"pmid": p["pmid"]} for p in (linked or {}).get(t["id"], [])]}
                      for t in trials]
    return (f"<h2>{len(trials)} trial records from {escape(name)}</h2>{stale(export)}{note}"
            f"{receipt.card(kept)}"
            f"<div class='card'><p class='big'>{counts}</p>{papers}<p class='mut'>Source: WHO "
            f"ICTRP, exported {escape(export['exported'] or 'on an unread date')}. Not for "
            "marketing or commercial use. The portal counts records and trials separately: "
            "compare both with the number here, because a second registration of a trial can "
            "be missing from the file, or listed as its own trial. Contact details are left "
            "out.</p></div>"
            f"{tables}<p><a href='/who'>Load another export</a></p>")
