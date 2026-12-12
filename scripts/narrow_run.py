"""The narrower word suggestions on new published searches. docs/narrow-words-protocol.md.

    python -X utf8 scripts/narrow_run.py words <data folder>    what each rule would show; no gains
    python -X utf8 scripts/narrow_run.py gains <data folder>    what each new-rule word finds and costs
"""
import json
import subprocess
import sys
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT)]

import seeded  # noqa: E402
from allsearch import eutils, ovid, words, xray  # noqa: E402
from published_measure import spelled_out  # noqa: E402

REPORT = ROOT / "reports" / "narrow-words.json"
SEEN = {"PMC10996021"}  # in the first six
OLD_RULE = "1609671:allsearch/words.py"


def old_words():
    module = types.ModuleType("allsearch.old_words")
    module.__package__ = "allsearch"
    source = subprocess.run(["git", "-C", str(ROOT), "show", OLD_RULE], capture_output=True,
                            check=True, encoding="utf-8").stdout
    exec(compile(source, OLD_RULE, "exec"), module.__dict__)
    return module


def carrying(report, line, shown):
    """Missed studies stopped at this line whose record has one of the words."""
    stopped = {p for b in report["blocks"] if b["wanted"] and b["line"] == line for p in b["blocks"]}
    return sorted((s["pmid"] for s in report["missed"] if s["pmid"] in stopped
                   and words._tokens(s, ("title", "keywords", "abstract")) & set(shown)), key=int)


def reviews_of(folder):
    every = json.loads((Path(folder) / "reviews.json").read_text(encoding="utf-8"))
    return [r for r in every if not r["left_out"] and r["id"] not in SEEN]


def show(folder):
    old, client = old_words(), eutils.PubMed(budget=6000)
    out = []
    for review in reviews_of(folder):
        raw = review["query_lines"]
        entry = {"id": review["id"], "title": review["title"], "lines": len(raw), "listed": len(review["included"]),
                 "refused": seeded.refusal(raw)}
        out.append(entry)
        if entry["refused"]:
            print(entry["id"], "refused:", entry["refused"], flush=True)
            continue
        report = xray.xray(raw, review["included"], client=client)
        if report["status"] != "complete":
            raise SystemExit(f"{review['id']}: {report['incomplete_reason']}")
        filters = words.trial_filters(raw)
        stopped = {}
        for block in report["blocks"]:
            if block["wanted"] and block["blocks"]:
                stopped.setdefault(block["line"], set()).update(block["blocks"])
        entry.update(in_pubmed=report["known"]["in_pubmed"], found=len(report["known"]["found"]),
                     records=report["records"], filter_lines_stopping=sorted(n for n in stopped if n in filters),
                     topic_lines_stopping={n: len(p) for n, p in stopped.items() if n not in filters},
                     new=[], old=[])
        for number, count, forms in words.words(report):
            if number not in filters:
                entry["new"] += [{"line": number, "word": w, "base": b, "on": c, "of": count} for w, c, b in forms]
        for number, count, forms, others in old.words(report):
            if number not in filters:
                shown = [w for w, _ in forms + others]
                entry["old"].append({"line": number, "words": shown, "studies_carrying": carrying(report, number, shown)})
        for number in entry["topic_lines_stopping"]:
            shown = [r["word"] for r in entry["new"] if r["line"] == number]
            entry.setdefault("new_studies_carrying", {})[number] = carrying(report, number, shown)
        print(entry["id"], entry["found"], "of", entry["in_pubmed"], "topic lines", entry["topic_lines_stopping"],
              "new", [(r["base"], r["word"]) for r in entry["new"]], flush=True)
    REPORT.write_text(json.dumps({"protocol": "docs/narrow-words-protocol.md", "code_commit": seeded.commit(),
                                  "requests": client.used, "reviews": out}, indent=1), encoding="utf-8")


def gains(folder):
    data = json.loads(REPORT.read_text(encoding="utf-8"))
    client = eutils.PubMed(budget=6000)
    for review in reviews_of(folder):
        entry = next(e for e in data["reviews"] if e["id"] == review["id"])
        if entry["refused"] or not entry["new"]:
            continue
        raw, included = review["query_lines"], review["included"]
        records, found, _ = seeded.searched(client, raw, included)
        for row in entry["new"]:
            changed = list(raw)
            changed[row["line"] - 1] = f"{spelled_out(raw[row['line'] - 1])} or {row['word']}.ti,ab."
            row["refused"] = seeded.refusal(changed)
            if not row["refused"]:
                more, got, _ = seeded.searched(client, changed, included)
                row.update(gained=len(got - found), lost=len(found - got), extra_records=more - records)
            print(entry["id"], row, flush=True)
    data["gain_requests"] = client.used
    REPORT.write_text(json.dumps(data, indent=1), encoding="utf-8")


if __name__ == "__main__":
    {"words": show, "gains": gains}[sys.argv[1]](sys.argv[2])
