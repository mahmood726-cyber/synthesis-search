"""Draw the OpenAlex comparison sample (docs/openalex-protocol.md). Offline.

Writes the twenty strategies, each with its sampled original records and included
studies, to data/raw/openalex-sample.json. Only already-scored strategies are read.
"""
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]

import benchmark  # noqa: E402
import heldout_dta  # noqa: E402

SALT = "allsearch-openalex-2026-11-30"
TRIED = "CD010778"  # run on the website beforehand, chosen by hand
STRATEGIES, RECORDS = 20, 100
SETS = (("dev", "clef2019-intervention-dev", "fidelity-dev-narrow-phrases"),
        ("test1", "clef2019-intervention-heldout", "fidelity-testing-narrow-phrases"),
        ("dta", "clef2019-dta-heldout", "fidelity-dta-narrow-phrases"))
OUT = ROOT / "data" / "raw" / "openalex-sample.json"


def order(*parts):
    return hashlib.sha256(":".join((SALT,) + parts).encode()).hexdigest()


def strategies(topics, count=STRATEGIES, tried=TRIED):
    """The first `count` topics in hash order, each distinct strategy once."""
    seen, out = set(), []
    for topic in sorted((t for t in topics if t["id"] != tried), key=lambda t: order(t["id"])):
        text = " ".join(" ".join(topic["query_lines"]).split()).lower()
        if text not in seen:
            seen.add(text)
            out.append(topic)
        if len(out) == count:
            break
    return out


def records(topic_id, pmids, count=RECORDS):
    return sorted(set(pmids), key=lambda p: order(topic_id, p))[:count]


def main():
    topics, source, saved = [], {}, {}
    for name, bench, report in SETS:
        data = json.loads((ROOT / "data" / "benchmark" / f"{bench}.json").read_text("utf-8"))
        rows = json.loads((ROOT / "reports" / f"{report}.json").read_text("utf-8"))["topics"]
        saved.update({r["id"]: r for r in rows})
        for topic in data["topics"]:
            topics.append(topic)
            source[topic["id"]] = (name, data)
    chosen = strategies(topics)
    repo = ROOT / "data" / "external" / "clef-tar"
    originals = {}
    out = []
    for topic in chosen:
        name, data = source[topic["id"]]
        if name not in originals:
            originals[name] = (heldout_dta.originals(repo, data) if name == "dta" else
                               benchmark.original_results(repo, data["commit"], data["split"]))
        ids = originals[name][topic["id"]]
        out.append({"id": topic["id"], "set": name, "lines": topic["query_lines"],
                    "original": len(set(ids)), "sample": records(topic["id"], ids),
                    "included": topic["included"], "saved": saved.get(topic["id"])})
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out), encoding="utf-8")
    for number, row in enumerate(out, 1):
        print(number, row["set"], row["id"], "| original", row["original"],
              "| sampled", len(row["sample"]), "| included", len(row["included"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
