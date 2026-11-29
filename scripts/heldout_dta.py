"""The one-time translator score on diagnostic-accuracy strategies. See docs/dta-protocol.md.

Topics are chosen by name before any topic file is opened. Half are scored; the other
half is never opened by this script.
"""
import argparse
import datetime as dt
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import benchmark  # noqa: E402
import exposure  # noqa: E402
import fidelity  # noqa: E402  (scripts/fidelity.py)
import heldout  # noqa: E402
from allsearch import eutils  # noqa: E402

TASK = "2019-TAR/Task2"
SPLITS = (f"{TASK}/Testing/DTA", f"{TASK}/Training/DTA")
SEEN_SPLITS = (f"{TASK}/Testing/Intervention", f"{TASK}/Training/Intervention")
SALT = "allsearch-dta-2026-11-29"
PROTOCOL = ROOT / "docs" / "dta-protocol.md"
FROZEN = ROOT / "data" / "benchmark" / "clef2019-dta-heldout.json"
OUT = ROOT / "reports" / "fidelity-dta.json"

# A PubMed-syntax field tag, such as [tiab] or [Mesh:noexp].
PUBMED_TAG = re.compile(
    r"\[\s*(?:mesh(?: terms)?|majr|mh|tiab|tw|text word|ti|ab|title|title/abstract|pt|"
    r"publication type|sh|subheading|all fields|all|nm|dp|pdat)\s*(?::noexp)?\s*\]", re.I)
# Any one of these marks a line written for Ovid.
OVID_MARK = re.compile(
    r"(?:^|[\s(])exp\s+[^\s)]"                                     # exploded heading
    r"|\.(?:ti|ab|tw|mp|pt|sh|fs|kw|kf|hw|nm|rn|xs|ot|af)\b"      # field suffix
    r"|\badj\d*\b"                                                 # adjacency
    r"|[A-Za-z)\"']/(?:(?!or\b)[a-z]{2}(?:,\s*[a-z]{2})*)?(?=\s|$|\))"  # heading, /di
    r"|\b(?:or|and)/\d+\s*-\s*\d+", re.I)                          # line range


def names(repo, commit, split):
    """Topic IDs in a split, from file names alone."""
    paths = benchmark._git(repo, "ls-tree", "-r", "--name-only", commit, split).splitlines()
    return sorted(p.rsplit("/", 1)[-1] for p in benchmark.topic_paths(paths))


def halves(ids):
    """(scored, sealed): the same split every time, fixed by the topic names."""
    ordered = sorted(set(ids), key=lambda i: hashlib.sha256(f"{SALT}:{i}".encode()).hexdigest())
    middle = (len(ordered) + 1) // 2
    return sorted(ordered[:middle]), sorted(ordered[middle:])


def not_ovid(lines):
    """Why a strategy is not an Ovid strategy, or None if it is. No translator involved."""
    text = "\n".join(lines)
    if PUBMED_TAG.search(text):
        return "uses PubMed field tags"
    if not any(OVID_MARK.search(line) for line in lines):
        return "no Ovid heading, field, adjacency or line-range mark"
    return None


def build(repo, commit, shown):
    """The frozen test set, with every topic left out and why."""
    seen = {i for split in SEEN_SPLITS for i in names(repo, commit, split)}
    where = {}
    for split in SPLITS:
        for topic in names(repo, commit, split):
            where.setdefault(topic, split)  # a repeated ID is taken from the first split
    if not where:
        raise ValueError("no diagnostic-accuracy topics found")
    scored, sealed = halves(set(where) - seen)
    open_now = {i for i in scored if i not in shown}
    topics, unreadable, left_out = [], [], []
    for split in SPLITS:
        wanted = {i for i in open_now if where[i] == split}
        if not wanted:
            continue
        part = benchmark.build(repo, split=split, ref=commit, role="held-out", only=wanted,
                               unreadable=unreadable)
        for topic in part["topics"]:
            reason = not_ovid(topic["query_lines"])
            if reason:
                left_out.append({"id": topic["id"], "reason": reason})
            else:
                topics.append(dict(topic, split=split))
    return {"source": "https://github.com/CLEF-TAR/tar", "licence": "MIT", "commit": commit,
            "split": f"{TASK} DTA, scored half", "role": "held-out",
            "limit": "All relevant PMIDs lie inside the original MEDLINE result set.",
            "topics": sorted(topics, key=lambda t: t["id"]),
            "scored_half": scored, "sealed_half": sealed,
            "excluded_as_intervention": sorted(set(where) & seen),
            "excluded_as_shown": sorted(set(scored) - open_now),
            "excluded_not_ovid": sorted(left_out, key=lambda r: r["id"]),
            "unreadable": sorted(unreadable, key=lambda r: r["id"])}


def originals(repo, data):
    found = {}
    for split in SPLITS:
        wanted = {t["id"] for t in data["topics"] if t["split"] == split}
        if wanted:
            found.update(benchmark.original_results(repo, data["commit"], split, only=wanted))
    return found


def already_scored(path):
    if not path.exists():
        return False
    return json.loads(path.read_text(encoding="utf-8"))["totals"]["not_finished"] == 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", default=ROOT / "data" / "external" / "clef-tar")
    parser.add_argument("--sessions", default=exposure.SESSIONS)
    parser.add_argument("--budget", type=int, default=2000)
    parser.add_argument("--wait", action="store_true",
                        help="wait for off-peak hours before starting")
    args = parser.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    try:
        translator = heldout.frozen_commit(PROTOCOL.read_text(encoding="utf-8"))
        heldout.unchanged(ROOT, translator)
        if already_scored(OUT):
            raise ValueError(f"{OUT.name} already holds a finished score; it is run once")
        if args.wait:
            fidelity.wait_for_off_peak(lambda: dt.datetime.now(dt.timezone.utc))
        client = eutils.PubMed(budget=args.budget)
        repo = Path(args.repo)
        if FROZEN.exists():  # resuming: the set was fixed before the first request
            data = json.loads(FROZEN.read_text(encoding="utf-8"))
        else:
            commit = json.loads(benchmark.FROZEN.read_text(encoding="utf-8"))["commit"]
            data = build(repo, commit, exposure.shown_topics(args.sessions))
            FROZEN.write_text(json.dumps(data, indent=1) + "\n", encoding="utf-8",
                              newline="\n")
        summary = fidelity.run(data, originals(repo, data), client, OUT)
    except (ValueError, RuntimeError, OSError, KeyError,
            subprocess.CalledProcessError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    print(f"translator {translator}: {heldout.verdict(summary)}")
    for key in ("excluded_as_intervention", "excluded_as_shown", "excluded_not_ovid",
                "unreadable"):
        print(key, len(data[key]))
    return 0 if not summary["not_finished"] else 1


if __name__ == "__main__":
    sys.exit(main())
