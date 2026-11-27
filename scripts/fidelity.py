"""Run the retrieval check on the development topics and save it topic by topic.

A rerun reuses any topic whose translated query has not changed, so a job that stops
(budget, network, end of off-peak hours) can be resumed. The held-out Testing topics
are not read by this script.
"""
import argparse
import json
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import benchmark  # noqa: E402
from allsearch import eutils, fidelity, pubmed, stats  # noqa: E402


def totals(rows, topics):
    ran = [r for r in rows if r["status"] == "run" and r["share"] is not None]
    shares = [r["share"] for r in ran]
    retrieved = sum(r["retrieved"] for r in ran)
    available = sum(r["original"] - r["no_longer_in_pubmed"] for r in ran)
    return {
        "topics": topics, "measured": len(ran),
        "not_translated": sum(r["status"] == "not translated" for r in rows),
        "not_finished": topics - len(rows) + sum(r["status"] == "failed" for r in rows),
        "median_share": statistics.median(shares) if shares else None,
        "lowest_share": min(shares) if shares else None,
        "pooled_share": retrieved / available if available else None,
        "median_widening": statistics.median(r["widening"] for r in ran) if ran else None,
        "included_found": sum(r["included_found"] for r in ran),
        "included": sum(r["included"] for r in ran),
    }


def previous(path, commit):
    """Finished rows of an earlier run on the same benchmark, by topic."""
    if not path.exists():
        return {}
    saved = json.loads(path.read_text(encoding="utf-8"))
    if saved.get("commit") != commit:
        return {}
    return {r["id"]: r for r in saved["topics"] if r["status"] == "run"}


def run(data, originals, client, out):
    """Measure every topic not already finished, saving the file after each one."""
    earlier = previous(out, data["commit"])
    rows, waiting, stopped = {}, [], ""
    for item in data["topics"]:
        name = item["id"]
        pids = originals.get(name, [])
        if len(pids) != item["original_result_count"]:
            raise ValueError(f"{name}: {len(pids)} original PMIDs, benchmark says "
                             f"{item['original_result_count']}")
        try:
            query, _ = pubmed.translate(item["query_lines"])
        except pubmed.Untranslatable as error:
            rows[name] = {"id": name, "title": item["title"],
                          "status": "not translated", "reason": str(error)}
            continue
        saved = earlier.get(name)
        if saved and saved["query_sha256"] == stats.digest([query]):
            rows[name] = saved
        else:
            waiting.append((item, pids))

    def save():
        ordered = [rows[t["id"]] for t in data["topics"] if t["id"] in rows]
        summary = totals(ordered, len(data["topics"]))
        result = {"commit": data["commit"], "split": data["split"], "stopped": stopped,
                  "totals": summary, "topics": ordered}
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8", newline="\n")
        return summary

    save()
    for item, pids in waiting:
        row = {"id": item["id"], "title": item["title"]}
        try:
            row.update(status="run", **fidelity.measure(
                item["query_lines"], pids, client, included=item["included"]))
        except eutils.BudgetExhausted as error:
            stopped = str(error)
            break
        except (pubmed.Untranslatable, eutils.PubMedError) as error:
            row.update(status="failed", reason=str(error))
        rows[item["id"]] = row
        save()
        share = row.get("share")
        print(item["id"], row["status"], "" if share is None else f"{share:.3f}",
              row.get("reason", ""), flush=True)
    summary = dict(save(), requests=client.used, stopped=stopped)
    print(json.dumps(summary))
    return summary


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", default=ROOT / "data" / "external" / "clef-tar")
    parser.add_argument("--out", default=ROOT / "reports" / "fidelity-dev.json")
    parser.add_argument("--budget", type=int, default=400,
                        help="over 100 only runs off-peak (NCBI policy)")
    args = parser.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    try:
        client = eutils.PubMed(budget=args.budget)
        data = json.loads(benchmark.FROZEN.read_text(encoding="utf-8"))
        originals = benchmark.original_results(Path(args.repo), data["commit"], data["split"])
        summary = run(data, originals, client, Path(args.out))
    except (ValueError, RuntimeError, OSError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    return 0 if not summary["not_finished"] else 1


if __name__ == "__main__":
    sys.exit(main())
