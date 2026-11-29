"""Download a search's records for screening software.

Records come in PubMed's own MEDLINE text format (.nbib), not one assembled here.
Everything or nothing: a partial file would quietly drop records from a review.
"""
from . import headings, ovid

MOST = 10_000  # PubMed's search service hands out no more identifiers than this
FORMATS = {"nbib": "nbib", "pmids": "txt"}  # format: file name ending


class ExportError(ValueError):
    pass


def every_pmid(client, lines):
    """All the records of a strategy, searched as the run page searches it."""
    _, _, count, ids, _ = headings.search(client, ovid.parse(lines), retmax=MOST)
    if count > MOST:
        raise ExportError(
            f"the search returns {count:,} records and PubMed's service gives out at most "
            f"{MOST:,}. Nothing was saved. Narrow the search, or split it by date and "
            "download each part.")
    if not count:
        raise ExportError("the search returns no records: there is nothing to save")
    if len(ids) != count or len(set(ids)) != count:
        raise ExportError(f"PubMed reported {count:,} records but listed {len(set(ids)):,}. "
                          "Nothing was saved.")
    return ids


def export(client, lines, form="nbib"):
    """(file text, number of records)."""
    if form not in FORMATS:
        raise ExportError(f"unknown download format {form!r}")
    ids = every_pmid(client, lines)
    text = client.medline(ids) if form == "nbib" else "".join(f"{p}\n" for p in ids)
    return text, len(ids)
