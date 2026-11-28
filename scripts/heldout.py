"""The one-time held-out score of the translator. See docs/heldout-protocol.md.

Nothing in the Testing folders is opened until the protocol names a frozen translator
commit and an agreed pass mark, and allsearch/ matches that commit.
"""
import argparse
import datetime as dt
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import benchmark  # noqa: E402
import fidelity  # noqa: E402  (scripts/fidelity.py)
from allsearch import eutils  # noqa: E402

SPLIT = "2019-TAR/Task2/Testing/Intervention"
PROTOCOL = ROOT / "docs" / "heldout-protocol.md"
FROZEN = ROOT / "data" / "benchmark" / "clef2019-intervention-heldout.json"
OUT = ROOT / "reports" / "fidelity-heldout.json"
# Must equal the pass mark written in the protocol when it is agreed.
PASS_MARK = {"median_share": 0.99, "topics_at_floor": 0.90, "translated": 0.80}


def entry(text, name):
    found = re.search(rf"^\|\s*{re.escape(name)}\s*\|([^|\n]*)\|\s*$", text, re.M)
    if not found:
        raise ValueError(f"the protocol has no '{name}' row")
    return found.group(1).strip()


def frozen_commit(text):
    """The commit to score, or an error saying what is still missing."""
    agreed = entry(text, "Pass mark agreed")
    if not re.match(r"\d{4}-\d{2}-\d{2}\b", agreed):
        raise ValueError("the pass mark has not been agreed (enter the date it was)")
    commit = entry(text, "Translator commit").strip("`")
    if not re.fullmatch(r"[0-9a-f]{7,40}", commit):
        raise ValueError("no translator commit is frozen in the protocol")
    return commit


def unchanged(root, commit):
    """Raise unless allsearch/ on disk is exactly what the frozen commit holds."""
    def git(*args):
        return subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True)
    differs = git("diff", "--quiet", commit, "--", "allsearch")
    extra = git("status", "--porcelain", "--untracked-files=all", "--", "allsearch")
    if differs.returncode not in (0, 1) or extra.returncode != 0:
        raise ValueError(f"git could not compare allsearch/ with {commit}")
    if differs.returncode == 1 or extra.stdout.strip():
        raise ValueError(f"allsearch/ differs from the frozen commit {commit}")


def eligible(data, development):
    """Drop topics already seen in development, and say which."""
    seen = {t["id"] for t in development["topics"]}
    overlap = sorted(t["id"] for t in data["topics"] if t["id"] in seen)
    return dict(data, topics=[t for t in data["topics"] if t["id"] not in seen],
                excluded_as_development=overlap)


def verdict(summary):
    """'passed', 'fell short' or 'incomplete' against the pass mark."""
    if summary["not_finished"] or not summary["topics"]:
        return "incomplete"
    met = (summary["measured"] > 0
           and summary["median_share"] >= PASS_MARK["median_share"]
           and summary["share_of_topics_at_floor"] >= PASS_MARK["topics_at_floor"]
           and summary["measured"] / summary["topics"] >= PASS_MARK["translated"])
    return "passed" if met else "fell short"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", default=ROOT / "data" / "external" / "clef-tar")
    parser.add_argument("--budget", type=int, default=600)
    parser.add_argument("--wait", action="store_true",
                        help="wait for off-peak hours before starting")
    args = parser.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    try:
        commit = frozen_commit(PROTOCOL.read_text(encoding="utf-8"))
        unchanged(ROOT, commit)
        if args.wait:
            fidelity.wait_for_off_peak(lambda: dt.datetime.now(dt.timezone.utc))
        client = eutils.PubMed(budget=args.budget)
        development = json.loads(benchmark.FROZEN.read_text(encoding="utf-8"))
        repo = Path(args.repo)
        data = eligible(benchmark.build(repo, split=SPLIT, ref=development["commit"],
                                        role="held-out"), development)
        FROZEN.write_text(json.dumps(data, indent=1) + "\n", encoding="utf-8", newline="\n")
        originals = benchmark.original_results(repo, data["commit"], SPLIT)
        summary = fidelity.run(data, originals, client, OUT)
    except (ValueError, RuntimeError, OSError, subprocess.CalledProcessError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    print(f"translator {commit}: {verdict(summary)}; "
          f"excluded as development: {data['excluded_as_development']}")
    return 0 if not summary["not_finished"] else 1


if __name__ == "__main__":
    sys.exit(main())
