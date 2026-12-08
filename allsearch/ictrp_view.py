"""The WHO page: how to export from ICTRP, the files waiting, and the trials in one."""
from html import escape

import datetime as dt

from . import downloads, eutils, ictrp, receipt

PUBMED = "https://pubmed.ncbi.nlm.nih.gov/"
PAPERS = 5  # shown per trial; the rest are counted
ROWS_SHOWN = 300  # rows shown per table; a receipt still lists every trial


def files(folder):
    """The exports in a folder, newest first."""
    try:
        found = [p for p in folder.glob(ictrp.PATTERN) if p.is_file()]
        return sorted(found, key=lambda p: p.stat().st_mtime, reverse=True)
    except OSError:
        return []


DROP = ("<label for='upload'>Or drag export files onto this box (any name, any folder; "
        "several at once)</label><input id='upload' class='drop' type='file' name='upload' "
        "accept='.xml,text/xml' multiple>")


CAPTURE_MINUTES = 20


def capture_start(words="", link=True):
    """The first step of the one-button capture."""
    return ("<h2>Get WHO trials with a guided capture</h2><div class='card'><p>You do the three steps "
            "on WHO's portal; Synthesis Search waits, notices the file you save, and does the rest: "
            "reads it, joins it with any you already have, and looks for PubMed papers.</p>"
            "<p class='mut'>The portal's robots file asks every automated program to stay out, "
            "so Synthesis Search does not click for you. Every click on WHO's site, including "
            "accepting its terms, is yours.</p>"
            "<form method='get' action='/who/capture'><input type='hidden' name='go' value='1'>"
            "<label for='cw'>What you will search for on the portal (optional; goes in the "
            "receipt)</label>"
            f"<input id='cw' name='words' maxlength='300' value='{escape(words)}'>"
            "<label class='check'><input type='checkbox' name='link' value='1'"
            f"{' checked' if link else ''}>Find published papers in PubMed (sends the trial "
            "numbers to NCBI)</label><button>Start</button></form></div>")


def capture_waiting(next_url, words, minutes_left, kept, folder=""):
    """Waiting for the person to save the export; the page looks again by itself."""
    have = (f"<p class='mut'>{kept} file(s) from earlier searches will be combined with the "
            "new one.</p>" if kept else "")
    return ("<h2>Waiting for your WHO export</h2><div class='card'><ol>"
            f"<li><a href='{ictrp.SITE}' target='_blank' rel='noopener noreferrer'>Open the WHO "
            "ICTRP search</a> (a new tab) and search for "
            + (f"<input readonly value='{escape(words)}' size='40' aria-label='words to search'>"
               if words else "what you want") +
            "</li><li>Press <b>Export results to XML</b>, read WHO's terms, press <b>I agree</b> "
            "if you accept them, then <b>Export all trials to XML</b>.</li><li>Come back to this "
            "tab. It looks every few seconds for a file named "
            f"<code>{escape(ictrp.PATTERN)}</code> saved in "
            f"<code>{escape(str(folder) or 'your Downloads folder')}</code> after you pressed "
            "Start, and carries on when it appears."
            f"</li></ol>{have}<p class='mut'>Waiting up to {minutes_left} more minutes. "
            "<a href='/who'>Use files already in Downloads instead</a>.</p></div>")


def portal_fields(portal=("", "")):
    """Where the user can note what they searched for on the WHO portal (for the receipt)."""
    return ("<label for='who_terms'>What you searched for on the WHO portal (optional; goes "
            "in the receipt as you typed it)</label><input id='who_terms' name='who_terms' "
            f"maxlength='300' value='{escape(portal[0])}'>"
            "<label for='who_date'>The date you searched it (optional)</label>"
            f"<input id='who_date' name='who_date' maxlength='40' value='{escape(portal[1])}'>")


def start(exports, folder=""):
    """exports: [(value, label)] of the files that can be opened, newest first."""
    options = "".join(
        f"<label class='check'><input type='checkbox' name='who' value='{escape(value)}'"
        f"{' checked' if n == 0 else ''}>{escape(label)}"
        f"{' (newest)' if n == 0 else ''}</label>" for n, (value, label) in enumerate(exports[:12]))
    where = (f"Looking for files named <code>{escape(ictrp.PATTERN)}</code> in "
             f"<code>{escape(str(folder))}</code>. " if folder else "")
    waiting = (f"{options}<p class='mut'>{where}Tick one or several (they are combined, repeated records kept once), or drop "
               "more below.</p>"
               if exports else
               f"<p><b>No export found yet.</b> {where}A file with another name, or saved "
               "elsewhere, can be dropped on the box below. Otherwise do the three steps, "
               "then <a href='/who'>look again</a>.</p>")
    chooser = ("<form method='post' action='/who' enctype='multipart/form-data'>"
               f"{waiting}{DROP}{portal_fields()}"
               "<label class='check'><input type='checkbox' name='link' value='1' checked>"
               "Find published papers in PubMed (sends the trial numbers to NCBI)</label>"
               "<button>Show these trials</button></form>")
    return ("<h2>Trials from WHO's register of registers (optional)</h2>"
            "<p class='mut'>Adds trials from registers that ClinicalTrials.gov and the EU do not "
            "cover (China, India, Iran, Japan and others). It takes about five minutes and you "
            "do the clicks on WHO's site. Skip it if PubMed and the US and EU registers are "
            "enough: the search page works without it.</p>"
            "<p class='card'><b>Quickest:</b> <a href='/who/capture'>one-button capture</a>: you "
            "do the portal clicks, Synthesis Search notices the file and does the rest.</p>"
            "<div class='card'>"
            "<p>WHO ICTRP gathers trial registers from many countries. It has no free "
            "automatic link, so you export a file and Synthesis Search reads it. Choose the "
            "<b>XML</b> export, not CSV.</p><ol>"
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
    if trial["related"]:
        number += (f"<br><span class='mut'>related, not joined: "
                   f"{escape(', '.join(trial['related']))}</span>")
    if trial["other_records"] and not trial["same_as"] and not trial["related"]:
        number += "<br><span class='mut'>WHO says another registration exists; not in this file</span>"
    cells = [number, escape(trial["title"]),
             escape(trial["status"]) + ("<br><b>results posted</b>" if trial["has_results"]
                                        else ""),
             escape(trial["registered"]), escape(trial["size"]), escape(trial["processed"])]
    if linked is not None:
        found = linked.get(trial["id"], [])
        shown = "<br>".join(paper_link(p) for p in found[:PAPERS])
        if len(found) > PAPERS:
            shown += f"<br>and {len(found) - PAPERS} more"
        cells.append(shown or "<span class='mut'>no PubMed record carries this number</span>")
    return "<tr>" + "".join(f"<td>{c}</td>" for c in cells) + "</tr>"


def stale(export):
    """A warning if the export is old, ahead of today or unreadable, else nothing."""
    days = ictrp.age(export["exported"])
    if days is None:
        return "<p class='card bad'><b>The export date could not be read.</b></p>"
    if days < -1:
        return ("<p class='card bad'><b>The export date is in the future.</b> Check this "
                "computer's date, or whether the file was changed.</p>")
    if days > ictrp.STALE_DAYS:
        return (f"<p class='card bad'><b>This export is {days} days old.</b> WHO updates "
                "ICTRP weekly: export it again.</p>")
    return ""


def file_notes(export):
    """Warnings about what reading the file left out or changed."""
    notes = []
    if export["skipped"]:
        notes.append(f"{export['skipped']:,} record(s) had no trial number or register name "
                     "and were left out.")
    if export["cleaned"]:
        notes.append(f"{export['cleaned']:,} character(s) not allowed in XML were removed "
                     "before reading.")
    if export["linked_missing"]:
        notes.append(f"WHO marks {export['linked_missing']:,} record(s) as having another "
                     "registration that is not in this file.")
    return "".join(f"<p class='card warn'>{escape(n)}</p>" for n in notes)


def _trials_for_receipt(trials, linked):
    return [{"numbers": [{"id": t["id"], "register": t["register"], "source": ictrp.WHO_ICTRP,
                          "status": t["status"], "registered": t["registered"],
                          "processed": t["processed"]}],
             "joined_because": [f"names {', '.join(t['same_as'])}"] if t["same_as"] else [],
             "related_not_joined": t["related"],
             "papers": [{"pmid": p["pmid"]} for p in (linked or {}).get(t["id"], [])]}
            for t in trials]


def results(export, name, client=None, portal=("", "")):
    """The trials of one export, by register. client: a PubMed client, to link papers."""
    trials, linked, note = export["trials"], None, ""
    if client is not None:
        try:
            linked = ictrp.papers(client, trials)
        except eutils.PubMedError as error:
            note = f"<p class='card bad'><b>Papers were not looked up.</b> {escape(str(error))}</p>"
        skipped = ictrp.unsearchable(trials)
        if skipped:
            note += ("<p class='card warn'>Not looked up in PubMed, because the number cannot "
                     "be searched: " + escape(", ".join(skipped[:20]))
                     + ("" if len(skipped) <= 20 else " and more") + ".</p>")
    groups = {}
    for trial in trials:
        groups.setdefault(trial["register"], []).append(trial)
    ordered = sorted(groups.items(), key=lambda g: (-len(g[1]), g[0]))
    counts = ", ".join(f"{escape(r)} {len(t)}" for r, t in ordered)
    head = ["Trial number", "Title", "Status", "Registered", "Target size",
            "Processed by WHO ICTRP"]
    if linked is not None:
        head.append("PubMed papers with this number")
    tables = ""
    for register, group in ordered:
        more = (f"<p class='mut'>{len(group) - ROWS_SHOWN:,} more not shown; the receipt lists "
                "them all.</p>" if len(group) > ROWS_SHOWN else "")
        tables += (f"<h3>{escape(register)} ({len(group)})</h3><div style='overflow-x:auto'>"
                   "<table><tr>" + "".join(f"<th>{h}</th>" for h in head) + "</tr>"
                   + "".join(_row(t, linked) for t in group[:ROWS_SHOWN])
                   + f"</table></div>{more}")
    papers = ""
    if linked is not None:
        papers = (f"<p>{sum(bool(v) for v in linked.values())} of {len(trials)} records have a "
                  "paper in PubMed carrying their number. <b>None found does not mean "
                  "unpublished</b>: many papers carry no number.</p>")
    kept = receipt.build(who=(name, export), trials=None, portal=portal)
    kept["trials"] = _trials_for_receipt(trials, linked)
    day = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d")
    files_note = ""
    if len(export.get("files", ())) > 1:
        files_note = (f"<p class='mut'>{len(export['files'])} files combined; "
                      f"{export['repeated']:,} repeated record(s) kept once.</p>")
    plural = "" if len(trials) == 1 else "s"
    return (f"<h2>{len(trials):,} record{plural} from {escape(name)}: {export['distinct']:,} "
            f"distinct trial{'' if export['distinct'] == 1 else 's'} after joining on recorded "
            f"numbers</h2>{stale(export)}{file_notes(export)}{note}{receipt.card(kept)}"
            f"{downloads.who_files(trials, linked, day)}{files_note}"
            f"<div class='card'><p class='big'>{counts}</p>{papers}<p class='mut'>Source: WHO "
            f"ICTRP, exported {escape(export['exported'] or 'on an unread date')}. Not for "
            "marketing or commercial use. The portal counts records and trials separately; "
            "compare its two counts with these. Contact details are not kept or shown."
            f"</p></div>{tables}<p><a href='/who'>Load another export</a></p>")
