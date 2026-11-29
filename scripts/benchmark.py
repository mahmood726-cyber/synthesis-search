"""Freeze a development benchmark from CLEF TAR 2019 and score result lists.

Source: https://github.com/CLEF-TAR/tar (MIT licence), Task 2, Training,
Intervention. The Testing folders are held out and are never read here.

Limit: every relevant PMID in this benchmark lies inside the original MEDLINE
search result. It can test how well a translated query reproduces that search.
It cannot show what any other source adds.
"""
import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPLIT = "2019-TAR/Task2/Training/Intervention"
FROZEN = ROOT / "data" / "benchmark" / "clef2019-intervention-dev.json"
QRELS = {"included": ".content.2019.qrels", "screened_in": ".abs.2019.qrels"}


def parse_topic(text):
    topic = re.search(r"^Topic:\s*(\S+)", text, re.M)
    title = re.search(r"^Title:\s*(.+)$", text, re.M)
    if not (topic and title and "Query:" in text and "Pids:" in text):
        raise ValueError("topic file lacks Topic, Title, Query or Pids")
    query, pid_block = text.split("Query:", 1)[1].split("Pids:", 1)
    lines = [line.strip() for line in query.splitlines() if line.strip()]
    pids = pid_block.split()
    if not lines or not pids or not all(p.isdecimal() for p in pids):
        raise ValueError(f"{topic.group(1)}: empty query or bad PMID list")
    return {"id": topic.group(1), "title": title.group(1).strip(),
            "query_lines": lines, "pids": pids}


def parse_qrels(text):
    """Return {topic: set of PMIDs judged relevant}."""
    relevant = {}
    for number, line in enumerate(text.splitlines(), 1):
        if not line.strip():
            continue
        parts = line.split()
        if len(parts) != 4 or not parts[2].isdecimal() or parts[3] not in ("0", "1"):
            raise ValueError(f"bad qrels line {number}: {line!r}")
        found = relevant.setdefault(parts[0], set())
        if parts[3] == "1":
            found.add(parts[2])
    return relevant


def score(retrieved, gold):
    """Recall of a retrieved PMID collection against a non-empty gold set."""
    gold, retrieved = set(map(str, gold)), set(map(str, retrieved))
    if not gold:
        raise ValueError("gold set is empty: recall is undefined")
    hits = len(gold & retrieved)
    return {"gold": len(gold), "found": hits, "missed": sorted(gold - retrieved),
            "recall": hits / len(gold), "retrieved": len(retrieved),
            "needed_to_read": len(retrieved) / hits if hits else None}


def _git(repo, *args):
    done = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, check=True)
    if not done.stdout:
        raise RuntimeError(f"git {' '.join(args)} returned nothing")
    return done.stdout.decode("utf-8", "replace")


def topic_paths(paths, only=None):
    """Topic files in a listing; with `only`, just those named, so others stay unopened."""
    return [p for p in sorted(paths) if "/topics/" in p
            and (only is None or p.rsplit("/", 1)[-1] in only)]


def read_topics(repo, commit, paths, unreadable=None):
    """Parse topic files. With `unreadable`, a bad file is listed there instead of fatal."""
    topics = []
    for path in paths:
        text = _git(repo, "cat-file", "blob", f"{commit}:{path}")
        try:
            topics.append(parse_topic(text))
        except ValueError as error:
            if unreadable is None:
                raise
            unreadable.append({"id": path.rsplit("/", 1)[-1], "reason": str(error)})
    return topics


def original_results(repo, commit, split=SPLIT, only=None):
    """{topic: [PMIDs the original search retrieved]}, read at a fixed commit."""
    paths = _git(repo, "ls-tree", "-r", "--name-only", commit, split).splitlines()
    topics = read_topics(repo, commit, topic_paths(paths, only))
    return {t["id"]: list(dict.fromkeys(t["pids"])) for t in topics}


def build(repo, split=SPLIT, ref="HEAD", role="development", only=None, unreadable=None):
    """Freeze one split. Outside development, stray relevant PMIDs are counted, not fatal."""
    commit = _git(repo, "rev-parse", ref).strip()
    paths = _git(repo, "ls-tree", "-r", "--name-only", commit, split).splitlines()
    topics = read_topics(repo, commit, topic_paths(paths, only), unreadable)
    judged = {}
    for key, suffix in QRELS.items():
        matches = [p for p in paths if p.endswith(suffix)]
        if len(matches) != 1:
            raise ValueError(f"expected one {suffix} file, found {len(matches)}")
        judged[key] = parse_qrels(_git(repo, "cat-file", "blob", f"{commit}:{matches[0]}"))
    out = []
    for topic in topics:
        pids = set(topic.pop("pids"))
        row = dict(topic, original_result_count=len(pids))
        for key in QRELS:
            gold = judged[key].get(topic["id"], set())
            if gold - pids:
                if role == "development":
                    raise ValueError(f"{topic['id']}: {key} PMIDs outside the original results")
                row[f"{key}_outside_results"] = len(gold - pids)
            row[key] = sorted(gold & pids, key=int)
        out.append(row)
    return {"source": "https://github.com/CLEF-TAR/tar", "licence": "MIT",
            "commit": commit, "split": split, "role": role,
            "limit": "All relevant PMIDs lie inside the original MEDLINE result set.",
            "topics": out}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", default=ROOT / "data" / "external" / "clef-tar")
    parser.add_argument("--out", default=FROZEN)
    args = parser.parse_args(argv)
    data = build(Path(args.repo))
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(data, indent=1) + "\n", encoding="utf-8", newline="\n")
    topics = data["topics"]
    print(f"{len(topics)} topics; "
          f"{sum(bool(t['included']) for t in topics)} with included studies; "
          f"{sum(len(t['included']) for t in topics)} included PMIDs; "
          f"commit {data['commit'][:8]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
