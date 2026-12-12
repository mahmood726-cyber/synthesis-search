"""What does each suggested word find, and at what cost? docs/published-protocol.md, measure 5.

    python scripts/published_measure.py <data folder outside the repository>

Reads the words the web page showed from reports/published-words.json and adds the results to it.
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT)]

import seeded  # noqa: E402
from allsearch import eutils  # noqa: E402

REPORT = ROOT / "reports" / "published-words.json"


def spelled_out(text):
    """or/3-5 as 3 or 4 or 5, so that a word can be added to it."""
    return re.sub(r"^or/(\d+)\s*[-‐‑–]\s*(\d+)$",
                  lambda m: " or ".join(map(str, range(int(m[1]), int(m[2]) + 1))), text.strip())


def main(folder):
    reviews = json.loads((Path(folder) / "reviews.json").read_text(encoding="utf-8"))
    data = json.loads(REPORT.read_text(encoding="utf-8"))
    client = eutils.PubMed(budget=3000)
    data["reviews"] = []
    for review in reviews:
        if review["left_out"]:
            continue
        raw, included = review["query_lines"], review["included"]
        entry = {"id": review["id"], "title": review["title"], "lines": len(raw), "listed": len(included),
                 "refused": seeded.refusal(raw)}
        data["reviews"].append(entry)
        if entry["refused"]:
            continue
        known = client.matching(None, included)
        records, found, _ = seeded.searched(client, raw, included)
        entry.update(in_pubmed=len(known), found=len(found), records=records)
        print(entry, flush=True)
        for row in (r for r in data["judged"] if r["review"] == review["id"]):
            changed = list(raw)
            changed[row["line"] - 1] = f"{spelled_out(raw[row['line'] - 1])} or {row['word']}.ti,ab."
            row["refused"] = seeded.refusal(changed)
            if not row["refused"]:
                more, got, _ = seeded.searched(client, changed, included)
                row.update(gained=len(got - found), lost=len(found - got), extra_records=more - records)
            print(row, flush=True)
    data["requests"] = client.used
    REPORT.write_text(json.dumps(data, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main(sys.argv[1])
