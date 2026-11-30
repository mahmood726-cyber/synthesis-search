"""AllSearch's side of the OpenAlex comparison (docs/openalex-protocol.md).

Uses the saved measurement where the present translator gives the identical query,
otherwise measures again on PubMed within NCBI's limit for daytime jobs. Run
scripts/openalex_sample.py first.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]

import benchmark  # noqa: E402
import heldout_dta  # noqa: E402
import openalex_sample  # noqa: E402
from allsearch import eutils, fidelity, pubmed, stats  # noqa: E402

OUT = ROOT / "reports" / "openalex-allsearch.json"


def passes(row):
    """Translated, at least 99% of original records, at most twice as many."""
    return (row.get("share") is not None and row.get("widening") is not None
            and row["share"] >= 0.99 and row["widening"] <= 2)


def applies(saved, query):
    """Is a saved measurement a measurement of exactly this query?"""
    return bool(saved) and saved.get("status") == "run" \
        and saved.get("query_sha256") == stats.digest([query])


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    rows = json.loads(openalex_sample.OUT.read_text(encoding="utf-8"))
    splits = {name: bench for name, bench, _ in openalex_sample.SETS}
    client = eutils.PubMed()  # the daytime budget
    out = []
    for row in rows:
        saved = row["saved"] or {}
        try:
            query = pubmed.translate(row["lines"], **saved.get("mesh", {}))[0]
        except pubmed.Untranslatable as error:
            out.append({"id": row["id"], "source": "present translator", "translated": False,
                        "reason": str(error), "passes": False})
            continue
        if applies(saved, query):
            source, result = "saved measurement", saved
        else:
            data = json.loads((ROOT / "data" / "benchmark" /
                               f"{splits[row['set']]}.json").read_text("utf-8"))
            repo = ROOT / "data" / "external" / "clef-tar"
            found = (heldout_dta.originals(repo, data) if row["set"] == "dta" else
                     benchmark.original_results(repo, data["commit"], data["split"]))
            source = "measured again"
            result = fidelity.measure(row["lines"], found[row["id"]], client,
                                      row["included"], sample=0)
        kept = {k: result.get(k) for k in ("share", "widening", "retrieved", "original",
                                           "no_longer_in_pubmed", "cutoff", "records_to_cutoff",
                                           "included", "included_found")}
        out.append(dict(kept, id=row["id"], source=source, translated=True,
                        passes=passes(result)))
    report = {"requests": client.used, "passed": sum(r["passes"] for r in out),
              "strategies": out}
    OUT.write_text(json.dumps(report, indent=1) + "\n", encoding="utf-8", newline="\n")
    for r in out:
        if not r["translated"]:
            print(r["id"], "refused")
            continue
        print(r["id"], r["source"], "| share %.4f" % r["share"], "| widening",
              None if r["widening"] is None else round(r["widening"], 2), "| included",
              r["included_found"], "/", r["included"], "|", "pass" if r["passes"] else "FAIL")
    print("passed", report["passed"], "of", len(out), "| PubMed requests", client.used)
    return 0


if __name__ == "__main__":
    sys.exit(main())
