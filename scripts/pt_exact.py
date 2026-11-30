"""Would searching .pt. as the exact publication type lose any original record?

Compares the translator as it is with one that searches [pt:noexp], on every strategy
already scored (sealed topics are in none of these files). Nothing in the project
changes. The full run is large: NCBI takes it at weekends or 9 PM-5 AM US Eastern.
`--plan` counts what would be done, without any request. A stopped run carries on.
"""
import argparse
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]

import benchmark  # noqa: E402
import fidelity  # noqa: E402  (scripts/fidelity.py)
import heldout_dta  # noqa: E402
from allsearch import eutils, pubmed, stats  # noqa: E402

SETS = {"dev": ("clef2019-intervention-dev", "fidelity-dev-narrow-phrases"),
        "testing": ("clef2019-intervention-heldout", "fidelity-testing-narrow-phrases"),
        "dta": ("clef2019-dta-heldout", "fidelity-dta-narrow-phrases")}
CACHE = ROOT / "data" / "raw" / "pt-exact.json"
OUT = ROOT / "reports" / "pt-exact.json"
CHUNK = 500
BASE = pubmed.Compiler


class Exact(BASE):
    """Searches a wanted .pt. term as that publication type only, as Ovid does."""

    def term(self, node, wanted, line):
        result = super().term(node, wanted, line)
        if wanted and set(node.fields) == {"pt"} and result.endswith("[pt]"):
            return result[:-len("[pt]")] + "[pt:noexp]"
        return result


def translate(compiler, lines, mesh):
    pubmed.Compiler = compiler
    try:
        return pubmed.translate(lines, **mesh)[0]
    except pubmed.Untranslatable:
        return None
    finally:
        pubmed.Compiler = BASE


def changed():
    """(set, topic, saved row, query as now, exact query) for every strategy that differs."""
    for name, (bench, report) in SETS.items():
        data = json.loads((ROOT / "data" / "benchmark" / f"{bench}.json").read_text("utf-8"))
        rows = {r["id"]: r for r in json.loads(
            (ROOT / "reports" / f"{report}.json").read_text("utf-8"))["topics"]}
        for topic in data["topics"]:
            row = rows.get(topic["id"])
            if not row or row["status"] != "run" or not row.get("cutoff"):
                continue
            mesh = row.get("mesh", {})
            now = translate(BASE, topic["query_lines"], mesh)
            exact = translate(Exact, topic["query_lines"], mesh)
            if now and exact and now != exact:
                yield name, data, topic, row, now, exact


def totals(rows):
    return {"strategies": len(rows),
            "newly_lost": sum(r["newly_lost"] for r in rows),
            "strategies_losing": sum(r["newly_lost"] > 0 for r in rows),
            "included_lost": sum(r["included_before"] - r["included_after"] for r in rows),
            "records_before": sum(r["records_before"] for r in rows),
            "records_after": sum(r["records_after"] for r in rows)}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan", action="store_true", help="count only; no requests")
    parser.add_argument("--budget", type=int, default=2500)
    args = parser.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    work = list(changed())
    needed = sum(2 * (math.ceil(row["original"] / CHUNK) + 1) for _, _, _, row, _, _ in work)
    print(f"{len(work)} strategies change; about {needed} PubMed requests")
    if args.plan:
        return 0
    repo = ROOT / "data" / "external" / "clef-tar"
    try:
        client = eutils.PubMed(budget=args.budget)
        cache = json.loads(CACHE.read_text("utf-8")) if CACHE.exists() else {}
        CACHE.parent.mkdir(parents=True, exist_ok=True)
        originals, results = {}, []
        for name, data, topic, row, now, exact in work:
            if name not in originals:
                originals[name] = (
                    heldout_dta.originals(repo, data) if name == "dta" else
                    benchmark.original_results(repo, data["commit"], data["split"]))
            ids = sorted(set(originals[name][topic["id"]]), key=int)

            def measure(query):
                key = f"{name} {topic['id']} {stats.digest([query])}"
                if key not in cache:
                    found = client.matching(query, ids, size=CHUNK)
                    count = client.search(
                        f'({query}) AND ("1800/01/01"[edat] : "{row["cutoff"]}"[edat])')[0]
                    cache[key] = {"found": sorted(found), "records": count,
                                  "included": len(set(topic["included"]) & found)}
                    CACHE.write_text(json.dumps(cache), encoding="utf-8")
                return cache[key]

            before, after = measure(now), measure(exact)
            results.append({
                "set": name, "id": topic["id"],
                "newly_lost": len(set(before["found"]) - set(after["found"])),
                "records_before": before["records"], "records_after": after["records"],
                "included_before": before["included"], "included_after": after["included"]})
            r = results[-1]
            print(name, topic["id"], "newly lost", r["newly_lost"], "| records",
                  r["records_before"], "->", r["records_after"], flush=True)
        report = {"code_commit": fidelity.code_commit(), "status": "development",
                  "totals": totals(results), "strategies": results}
        OUT.write_text(json.dumps(report, indent=1) + "\n", encoding="utf-8", newline="\n")
    except (ValueError, RuntimeError, OSError, KeyError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    print(json.dumps(report["totals"]), "| requests", client.used)
    return 0


if __name__ == "__main__":
    sys.exit(main())
