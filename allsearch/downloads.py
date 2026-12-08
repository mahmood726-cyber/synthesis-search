"""Files to keep from a results page, as links that need no script and no server step.

A link holds its file in the page (a data: address). Browsers limit those, so a file over
MAX_BYTES is left out and the page says so. Nothing is written to disk by the program.
"""
import base64
import csv
import io
from html import escape

MAX_BYTES = 1_500_000
FORMULA = ("=", "+", "@", "\t", "\r")  # a spreadsheet would run a cell that starts so


def _number(text):
    try:
        float(text)
        return True
    except ValueError:
        return False


def cell(value):
    """A value safe to open in a spreadsheet. A leading minus is a sign only when the whole
    cell is a plain number; otherwise it could start a formula."""
    text = "; ".join(map(str, value)) if isinstance(value, (list, tuple, set)) else str(value)
    if text.startswith(FORMULA) or (text.startswith("-") and not _number(text)):
        return "'" + text
    return text


def csv_bytes(header, rows):
    out = io.StringIO(newline="")
    writer = csv.writer(out, lineterminator="\r\n")
    writer.writerow(header)
    for row in rows:
        writer.writerow([cell(v) for v in row])
    return b"\xef\xbb\xbf" + out.getvalue().encode("utf-8")  # a BOM, so Excel reads UTF-8


def link(label, data, filename, mime):
    """HTML for one download, or a sentence saying the file was too large for the page."""
    if len(data) > MAX_BYTES:
        return (f"<span class='mut'>{escape(label)}: too large to hold in this page "
                f"({len(data):,} bytes); narrow the search.</span>")
    href = f"data:{mime};base64," + base64.b64encode(data).decode("ascii")
    return (f"<a download='{escape(filename)}' href='{href}'>{escape(label)} "
            f"({len(data):,} bytes)</a>")


def merged_files(trials, papers, day, coverage=()):
    """HTML links for a merged trial list: a CSV, and the linked PubMed IDs. coverage: lines
    saying what was sent and how much was taken, added as last rows so a reader of the CSV
    alone is not shown a list that looks complete."""
    header = ["group", "trial_numbers", "registers", "sources", "title", "statuses",
              "registered", "processed", "joined_because", "related_not_joined",
              "linked_pmids", "linked_pmids_in_your_search", "linked_because"]
    rows, pmids = [], []
    for t in trials:
        records = t["records"]
        rows.append([
            t["group"], list(dict.fromkeys(r["id"] for r in records)),
            list(dict.fromkeys(r["register"] for r in records)),
            list(dict.fromkeys(r["source"] for r in records)),
            next((r["title"] for r in records if r["title"]), ""),
            list(dict.fromkeys(r["status"] for r in records if r["status"])),
            list(dict.fromkeys(r["registered"] for r in records if r["registered"])),
            list(dict.fromkeys(r["processed"] for r in records if r["processed"])),
            t["why"], sorted({i for r in records for i in r.get("related", ())}),
            t["papers"], sorted(t["retrieved"]),
            sorted({e for p in t["papers"] for e in t["evidence"][p]})])
        pmids += t["papers"]
    for line in coverage:
        rows.append(["SEARCH NOTE"] + [""] * 3 + [line] + [""] * (len(header) - 5))
    ids = "\r\n".join(dict.fromkeys(pmids)) + ("\r\n" if pmids else "")
    return ("<p>" + link("Download the trial list (CSV)", csv_bytes(header, rows),
                         f"synthesis-search-trials-{day}.csv", "text/csv") + " · "
            + link("PubMed IDs of linked papers (.txt)", ids.encode("ascii"),
                   f"synthesis-search-linked-pmids-{day}.txt", "text/plain") + "</p>")


def who_files(trials, linked, day):
    """HTML links for a WHO-only list: a CSV, and the linked PubMed IDs when looked up."""
    header = ["register", "trial_number", "title", "status", "registered",
              "processed_by_who_ictrp", "target_size", "results_posted", "same_trial_as",
              "related_not_joined", "linked_pmids"]
    rows, pmids = [], []
    for t in trials:
        found = [p["pmid"] for p in (linked or {}).get(t["id"], [])]
        rows.append([t["register"], t["id"], t["title"], t["status"], t["registered"],
                     t["processed"], t["size"], "yes" if t["has_results"] else "",
                     t["same_as"], t["related"], found])
        pmids += found
    ids = "\r\n".join(dict.fromkeys(pmids)) + ("\r\n" if pmids else "")
    out = "<p>" + link("Download the list (CSV)", csv_bytes(header, rows),
                       f"synthesis-search-who-trials-{day}.csv", "text/csv")
    if linked is not None:
        out += " · " + link("PubMed IDs of linked papers (.txt)", ids.encode("ascii"),
                            f"synthesis-search-linked-pmids-{day}.txt", "text/plain")
    return out + "</p>"
