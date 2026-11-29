"""Run the retrieval check on the development topics and save it topic by topic.

A rerun reuses any topic whose translated query has not changed, so a job that stops
(budget, network, end of off-peak hours) can be resumed. The held-out Testing topics
are not read by this script (see heldout.py).
"""
import argparse
import datetime as dt
import json
import statistics
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import benchmark  # noqa: E402
from allsearch import eutils, fidelity, pubmed, stats  # noqa: E402


FLOOR = 0.90  # share of original records a topic should reach (pass mark)


def totals(rows, topics):
    ran = [r for r in rows if r["status"] == "run" and r["share"] is not None]
    shares = [r["share"] for r in ran]
    retrieved = sum(r["retrieved"] for r in ran)
    available = sum(r["original"] - r["no_longer_in_pubmed"] for r in ran)
    refused = sum(r["status"] == "not translated" for r in rows)
    widenings = [r["widening"] for r in ran if r["widening"] is not None]
    found = sum(r["included_found"] for r in ran)
    included = sum(r["included"] for r in ran)
    interval = stats.exact_interval(found, included)
    return {
        "topics": topics, "measured": len(ran),
        "not_translated": refused,
        "not_finished": topics - len(rows) + sum(r["status"] == "failed" for r in rows),
        "median_share": statistics.median(shares) if shares else None,
        "lowest_share": min(shares) if shares else None,
        "median_share_untranslated_as_zero":
            statistics.median(shares + [0.0] * refused) if shares or refused else None,
        "share_of_topics_at_floor":
            sum(s >= FLOOR for s in shares) / len(shares) if shares else None,
        "pooled_share": retrieved / available if available else None,
        "median_widening": statistics.median(widenings) if widenings else None,
        "included_found": found,
        "included": included,
        "included_interval": list(interval) if interval else None,
    }


def wait_for_off_peak(clock, sleep=time.sleep):
    """Sleep, a minute at a time, until NCBI accepts large jobs."""
    while not eutils.off_peak(clock()):
        sleep(60)


def previous(path, commit):
    """Finished rows of an earlier run on the same benchmark, by topic."""
    if not path.exists():
        return {}
    saved = json.loads(path.read_text(encoding="utf-8"))
    if saved.get("commit") != commit:
        return {}
    return {r["id"]: r for r in saved["topics"] if r["status"] == "run"}


def code_commit():
    """The commit that is running, marked if the translator differs from it."""
    def git(*args):
        return subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True)
    head = git("rev-parse", "--short", "HEAD")
    if head.returncode != 0 or not head.stdout.strip():
        return "unknown"
    changed = git("status", "--porcelain", "--", "allsearch", "scripts").stdout.strip()
    return head.stdout.strip() + (" with uncommitted changes" if changed else "")


def run(data, originals, client, out):
    """Measure every topic not already finished, saving the file after each one."""
    earlier = previous(out, data["commit"])
    made = {"code_commit": code_commit(),
            "at": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M UTC")}
    rows, waiting, stopped = {}, [], ""
    for item in data["topics"]:
        name = item["id"]
        pids = originals.get(name, [])
        if len(pids) != item["original_result_count"]:
            raise ValueError(f"{name}: {len(pids)} original PMIDs, benchmark says "
                             f"{item['original_result_count']}")
        saved = earlier.get(name)
        try:
            query, _ = pubmed.translate(item["query_lines"], **(saved or {}).get("mesh", {}))
        except Exception as error:  # a translator crash is a result, not a stop
            reason = str(error) if isinstance(error, pubmed.Untranslatable) else \
                f"translator error: {type(error).__name__}: {error}"
            rows[name] = {"id": name, "title": item["title"],
                          "status": "not translated", "reason": reason}
            continue
        # Rows saved before the MeSH look-ups have no record of them: redo those.
        if (saved and "mesh" in saved
                and saved["query_sha256"] == stats.digest([query])):
            rows[name] = saved
        else:
            waiting.append((item, pids))

    def save():
        ordered = [rows[t["id"]] for t in data["topics"] if t["id"] in rows]
        summary = totals(ordered, len(data["topics"]))
        result = {"commit": data["commit"], "split": data["split"], "stopped": stopped,
                  "run": dict(made, requests=client.used, reused=len(earlier),
                              warnings=sorted(f"{k}: {v}" for k, v in client.warnings)),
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
    parser.add_argument("--wait", action="store_true",
                        help="wait for off-peak hours before starting")
    args = parser.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    try:
        if args.wait:
            print("waiting for off-peak hours", flush=True)
            wait_for_off_peak(lambda: dt.datetime.now(dt.timezone.utc))
            print("off-peak: starting", flush=True)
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
