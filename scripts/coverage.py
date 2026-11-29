"""What PubMed and Europe PMC each hold of the studies reviews included.

The rules are in docs/coverage-protocol.md, written before the first run. Rows are
saved review by review; a rerun reuses reviews whose identifiers are unchanged.
"""
import argparse
import csv
import datetime as dt
import json
import re
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from allsearch import eutils, europepmc, stats  # noqa: E402

COMMIT = "7efde4a37bed9e8d71f19421b90eae3485184c4d"
DATA = ROOT / "data" / "external" / "synergy-7efde4a"
OUT = ROOT / "reports" / "coverage.json"
PAGE = ROOT / "docs" / "coverage.md"
CLASSES = ROOT / "data" / "coverage-classes.json"
GROUPS = ("health", "not", "unclear")
ELIGIBLE = 0.90
CHUNK = 50  # DOIs per request
CELLS = ("both", "only_pubmed", "only_europepmc", "neither")


def identifiers(row):
    """(pmid, doi) from a data row; either may be ''. Malformed values count as absent."""
    pmid = re.fullmatch(r"(?:https://pubmed\.ncbi\.nlm\.nih\.gov/)?(\d{1,9})/?",
                        (row.get("pmid") or "").strip())
    doi = re.sub(r"^https?://(dx\.)?doi\.org/", "", (row.get("doi") or "").strip(),
                 flags=re.I).lower()
    if not re.fullmatch(r'10\.\d{4,9}/[^\s"]+', doi):
        doi = ""
    return (pmid.group(1) if pmid else ""), doi


def read_review(path):
    """Included rows of one review: (distinct identified studies, rows, rows without)."""
    with open(path, encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        if not {"doi", "pmid", "label_included"} <= set(reader.fieldnames or ()):
            raise ValueError(f"{path.name}: columns are not as expected")
        included = [row for row in reader if row["label_included"] in ("1", "1.0")]
    pairs = [identifiers(row) for row in included]
    known = [p for p in pairs if any(p)]
    return list(dict.fromkeys(known)), len(included), len(included) - len(known)


def pubmed_dois(client, dois):
    """Which of these DOIs does some PubMed record carry?"""
    found = set()
    for start in range(0, len(dois), CHUNK):
        chunk = dois[start:start + CHUNK]
        count, ids = client.search(" OR ".join(f'"{d}"[aid]' for d in chunk), retmax=10_000)
        if count != len(ids):
            raise eutils.PubMedError("too many records for one DOI check")
        for record in client.describe(ids).values():
            found.update(set(record["dois"]) & set(chunk))
    return found


def measure(studies, client, other):
    pmids = sorted({p for p, _ in studies if p}, key=int)
    dois = sorted({d for _, d in studies if d})
    held = {"pubmed": (client.matching(None, pmids), pubmed_dois(client, dois)),
            "europepmc": (other.matching(None, pmids), other.dois(dois))}
    cells = dict.fromkeys(CELLS, 0)
    check = {"studies": 0, "pubmed": 0, "europepmc": 0}
    for pmid, doi in studies:
        in_pubmed, in_other = (pmid in by_id or doi in by_doi
                               for by_id, by_doi in (held["pubmed"], held["europepmc"]))
        name = ("both" if in_pubmed and in_other else "only_pubmed" if in_pubmed else
                "only_europepmc" if in_other else "neither")
        cells[name] += 1
        if pmid and doi and pmid in held["pubmed"][0]:
            check["studies"] += 1
            check["pubmed"] += doi in held["pubmed"][1]
            check["europepmc"] += doi in held["europepmc"][1]
    return {"cells": cells, "check": check}


def totals(rows):
    done = [r for r in rows if r["status"] == "run"]
    studies = sum(r["studies"] for r in done)
    cells = {c: sum(r["cells"][c] for r in done) for c in CELLS}
    check = {k: sum(r["check"][k] for r in done) for k in ("studies", "pubmed", "europepmc")}

    def median(cell):
        shares = [r["cells"][cell] / r["studies"] for r in done if r["studies"]]
        return statistics.median(shares) if shares else None

    return {"reviews": len(done), "studies": studies, "cells": cells,
            "rows_without_identifier": sum(r["without"] for r in done),
            "included_rows": sum(r["rows"] for r in done),
            "median_only_europepmc": median("only_europepmc"),
            "median_neither": median("neither"), "check": check}


def by_class(rows, classes):
    """Totals for each subject class. Every measured review must have one."""
    unclassed = sorted(r["id"] for r in rows if r["status"] == "run" and r["id"] not in classes)
    if unclassed or set(classes.values()) - set(GROUPS):
        raise ValueError(f"reviews without a known subject class: {unclassed}")
    return {g: totals([r for r in rows if classes.get(r["id"]) == g]) for g in GROUPS}


def load_classes(path):
    if not path.exists():
        return {}
    saved = json.loads(path.read_text(encoding="utf-8"))["reviews"]
    return {name: entry["class"] for name, entry in saved.items()}


def _class_table(classes):
    titles = {"health": "Health", "not": "Not health", "unclear": "Unclear"}
    lines = ["## By subject", "",
             "Classed after the all-subject figures were seen, from titles only, by a separate "
             "AI agent ([protocol](coverage-protocol.md), departure 1).", "",
             "| Subject | Reviews | Studies | Both | Only PubMed | Only Europe PMC | Neither |",
             "|---|---|---|---|---|---|---|"]
    for group, title in titles.items():
        t = classes[group]
        cells = " | ".join(f"{t['cells'][c]:,} ({_share(t['cells'][c], t['studies'])})"
                           for c in CELLS)
        lines.append(f"| {title} | {t['reviews']} | {t['studies']:,} | {cells} |")
    health = classes["health"]
    if health["reviews"]:
        lines += ["", f"Health reviews, median per review: only Europe PMC "
                  f"{health['median_only_europepmc']:.1%}, neither "
                  f"{health['median_neither']:.1%}."]
    return lines


def _share(part, whole):
    return f"{part / whole:.1%}" if whole else "n/a"


def markdown(result):
    t = result["totals"]
    n, cells, check = t["studies"], t["cells"], t["check"]
    labels = {"both": "Both PubMed and Europe PMC", "only_pubmed": "Only PubMed",
              "only_europepmc": "Only Europe PMC", "neither": "Neither"}
    left = [r for r in result.get("reviews", []) if r["status"] == "not eligible"]
    lines = ["# What each source holds", "",
             f"Run {result['run_at']}. Rules: [coverage-protocol.md](coverage-protocol.md). "
             "Numbers: `reports/coverage.json`.", "",
             f"{t['reviews']} eligible reviews of {result['reviews_in_data']} in the data, "
             f"**all subjects, not only health**. {n:,} included studies; "
             f"{t['rows_without_identifier']:,} included rows had no identifier and are left "
             "out.", "",
             f"**Not measured:** {len(left)} reviews, with "
             f"{sum(r['rows'] for r in left):,} included rows, fell below the protocol's rule "
             "that 90% of rows carry an identifier. The figures below describe the others.",
             "", "| Held by | Studies | Share |", "|---|---|---|"]
    lines += [f"| {labels[c]} | {cells[c]:,} | {_share(cells[c], n)} |" for c in CELLS]
    classed = result.get("by_class")
    if classed:
        lines += [""] + _class_table(classed)
    lines += ["", f"All subjects, per review (median): only Europe PMC {t['median_only_europepmc']:.1%}, "
              f"neither {t['median_neither']:.1%}.", "", "## Check on the method", "",
              f"{check['studies']:,} studies had both identifiers and were held by PubMed. "
              f"Looking them up by DOI alone found {_share(check['pubmed'], check['studies'])} "
              f"in PubMed and {_share(check['europepmc'], check['studies'])} in Europe PMC. "
              "How often a study with only a DOI is missed has not been measured.", "",
              "## Limits", "",
              "- Coverage, not search success: it says a source could be found to hold a "
              "study, not that a search would retrieve it.",
              ("- Subject classes were added after the fact and judged from titles alone."
               if classed else "- All subjects. A health-only figure has not been produced."),
              "- The included studies come from the reviews' own searches.",
              "- Leaving out studies without identifiers probably overstates coverage.", ""]
    return "\n".join(lines)


def run(paths, client, other, out, classes=None):
    earlier, measured_at = {}, ""
    if out.exists():
        saved = json.loads(out.read_text(encoding="utf-8"))
        earlier = {r["id"]: r for r in saved["reviews"]}
        measured_at = saved["run_at"]
    rows, stopped, fresh = [], "", False
    for path in paths:
        name = path.parent.name
        studies, included, without = read_review(path)
        base = {"id": name, "rows": included, "without": without, "studies": len(studies),
                "key": stats.digest(f"{p} {d}" for p, d in studies)}
        if not included or (included - without) / included < ELIGIBLE:
            rows.append(dict(base, status="not eligible"))
            continue
        old = earlier.get(name)
        if old and old["status"] == "run" and old["key"] == base["key"]:
            rows.append(old)
            continue
        if stopped:
            rows.append(dict(base, status="waiting"))
            continue
        fresh = True
        try:
            rows.append(dict(base, status="run", **measure(studies, client, other)))
        except eutils.BudgetExhausted as error:
            stopped = str(error)
            rows.append(dict(base, status="waiting"))
            continue
        except (eutils.PubMedError, europepmc.EuropePMCError) as error:
            rows.append(dict(base, status="failed", reason=str(error)))
        print(name, rows[-1]["status"], rows[-1].get("cells", rows[-1].get("reason")),
              flush=True)
        _save(out, rows, len(paths), stopped)
    result = _save(out, rows, len(paths), stopped, "" if fresh else measured_at)
    if classes and result["complete"]:
        result["by_class"] = by_class(rows, classes)
        _write(out, result)
    return result


def _write(out, result):
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8", newline="\n")


def _save(out, rows, count, stopped, measured_at=""):
    unfinished = sum(r["status"] in ("waiting", "failed") for r in rows) + count - len(rows)
    now = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    result = {"run_at": measured_at or now,
              "commit": COMMIT, "reviews_in_data": count, "complete": unfinished == 0,
              "not_finished": unfinished, "stopped": stopped, "totals": totals(rows),
              "reviews": rows}
    _write(out, result)
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=DATA)
    parser.add_argument("--budget", type=int, default=900,
                        help="PubMed requests; over 100 only runs off-peak (NCBI policy)")
    args = parser.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    try:
        source = json.loads((args.data / "SOURCE.json").read_text(encoding="utf-8"))
        if source["commit"] != COMMIT:
            raise ValueError("the data are not the version named in the protocol")
        paths = sorted(args.data.glob("datasets/*/*_ids.csv"))
        if not paths:
            raise ValueError("no review files found")
        result = run(paths, eutils.PubMed(budget=args.budget), europepmc.EuropePMC(), OUT,
                     load_classes(CLASSES))
    except (ValueError, RuntimeError, OSError, KeyError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    if not result["complete"]:
        print(f"incomplete: {result['not_finished']} review(s) left. {result['stopped']}")
        return 1
    PAGE.write_text(markdown(result), encoding="utf-8", newline="\n")
    print(json.dumps(result["totals"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
