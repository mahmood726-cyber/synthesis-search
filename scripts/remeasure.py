"""Re-measure the frozen test topics after a translator change. NOT an unseen test.

The one-time scripts (heldout.py, heldout_dta.py, heldout_sealed.py) refuse to run unless allsearch/
matches the commit frozen in their protocol, so they cannot be used after a fix. This script reuses their
frozen topic files and their saved reports, copies each report to reports/remeasure-<name>.json (the
protocol reports are never written), and re-measures only the topics whose translated query changed.
Every result is labelled as measured after the translator had seen these topics.

Then it runs scripts/scoreboard.py, which does the same for the 35 development topics.

    python scripts/remeasure.py --wait        waits for NCBI's off-peak hours (over 100 requests)
"""
import argparse
import datetime as dt
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]

import benchmark  # noqa: E402
import fidelity  # noqa: E402
import scoreboard  # noqa: E402
from allsearch import eutils  # noqa: E402

SETS = (
    ("intervention-heldout", "clef2019-intervention-heldout.json", "fidelity-heldout.json"),
    ("dta-heldout", "clef2019-dta-heldout.json", "fidelity-dta.json"),
    ("dta-sealed", "clef2019-dta-sealed.json", "fidelity-dta-sealed.json"),
)
NOTE = ("Measured after the translator was corrected (publication-type headings, 2026-12-04), "
        "on topics the translator had already been run on. This is a re-measurement, not an unseen test; "
        "the protocol report it started from is unchanged.")


def one(name, frozen, report, repo, budget):
    data = json.loads((ROOT / "data" / "benchmark" / frozen).read_text(encoding="utf-8"))
    out = ROOT / "reports" / f"remeasure-{name}.json"
    if not out.exists():
        shutil.copyfile(ROOT / "reports" / report, out)  # the starting point; resumable afterwards
    originals = {}
    for split in sorted({t.get("split", data["split"]) for t in data["topics"]}):  # DTA topics carry their own split
        wanted = {t["id"] for t in data["topics"] if t.get("split", data["split"]) == split}
        originals.update(benchmark.original_results(repo, data["commit"], split, only=wanted))
    summary = fidelity.run(data, originals, eutils.PubMed(budget=budget), out)
    saved = json.loads(out.read_text(encoding="utf-8"))
    saved["remeasure"] = {"note": NOTE, "started_from": f"reports/{report}",
                          "date": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M UTC")}
    out.write_text(json.dumps(saved, indent=1) + "\n", encoding="utf-8", newline="\n")
    return summary


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", default=ROOT / "data" / "external" / "clef-tar")
    parser.add_argument("--budget", type=int, default=600)
    parser.add_argument("--wait", action="store_true", help="wait for off-peak hours first")
    args = parser.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if args.wait:
        fidelity.wait_for_off_peak(lambda: dt.datetime.now(dt.timezone.utc))
    for name, frozen, report in SETS:
        print(f"== {name}", flush=True)
        try:
            summary = one(name, frozen, report, Path(args.repo), args.budget)
        except (ValueError, RuntimeError, OSError) as error:
            print(f"error in {name}: {error}", file=sys.stderr)
            return 2
        print(name, json.dumps(summary), flush=True)
    print("== scoreboard (35 development topics)", flush=True)
    return scoreboard.main(["--budget", str(args.budget)])


if __name__ == "__main__":
    sys.exit(main())
