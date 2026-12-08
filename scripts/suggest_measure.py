"""Take a heading out of a real strategy and see whether the suggestions give it back.

Protocol: docs/suggest-protocol.md (committed before measuring).

    python scripts/suggest_measure.py --dry    how many strategies have a heading to try
    python scripts/suggest_measure.py --wait   measure on PubMed, off-peak, resumable
"""
import argparse
import datetime as dt
import hashlib
import json
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]

import seeded  # noqa: E402
from allsearch import eutils, ovid, suggest, xray  # noqa: E402

TRIES = 8
NOTHING = "zzqxjvk.ti."  # a word no record holds


def _name(node):
    return node.name.lower()


def removals(topic, raw):
    """[(changed lines, line number, heading name, exploded)] in a fixed order."""
    lines = ovid.parse(raw)
    every = [_name(n) for line in lines for n in ovid._walk(line.node)
             if isinstance(n, ovid.Heading)]
    out = []
    for line in seeded.eligible(raw):
        if isinstance(line.node, ovid.Heading):
            options = [(NOTHING, line.node)]
        else:
            parts, label, bracketed = seeded._split_top(line.text)
            options = []
            for i, part in enumerate(parts):
                node = ovid.parse_line(part.strip(), 1).node
                if isinstance(node, ovid.Heading):
                    options.append((seeded._join_terms(parts[:i] + parts[i + 1:], label, bracketed), node))
        for text, node in options:
            if every.count(_name(node)) != 1:
                continue
            changed = list(raw)
            changed[line.number - 1] = text
            after = [_name(n) for x in ovid.parse(changed) for n in ovid._walk(x.node)
                     if isinstance(n, ovid.Heading)]
            if not seeded.refusal(changed) and sorted(after + [_name(node)]) == sorted(every):
                out.append((changed, line.number, node.name, node.explode))
    out.sort(key=lambda o: hashlib.sha256(f"{topic}:{o[1]}:{o[2]}".encode()).hexdigest())
    return out


def position(found, name):
    """(best place of the heading in any list, 1 first, or None; headings shown)."""
    places, shown = [], 0
    for _, _, items in found:
        shown += len(items)
        for place, (line, _) in enumerate(items, 1):
            written = re.sub(r'^exp\s+"?|"?/$', "", line)
            if written.lower() == name.lower():
                places.append(place)
    return (min(places) if places else None), shown


def measure_topic(client, item):
    raw = item["query_lines"]
    _, found, _ = seeded.searched(client, raw, item["included"])
    tried = 0
    for changed, number, name, exploded in removals(item["id"], raw)[:TRIES]:
        tried += 1
        try:
            _, kept, _ = seeded.searched(client, changed, found)
        except eutils.BudgetExhausted:
            raise
        except eutils.PubMedError:
            continue
        if found - kept:
            report = xray.xray(changed, sorted(found, key=int), client=client)
            if report["status"] != "complete":
                raise eutils.BudgetExhausted(report["incomplete_reason"])
            place, shown = position(suggest.headings(report), name)
            return {"id": item["id"], "line": number, "heading": name, "exploded": exploded,
                    "lost": len(found - kept), "known": len(found), "tried": tried,
                    "place": place, "shown": shown}
    return {"id": item["id"], "tried": tried, "no_harmful_removal": True}


def summarise(rows):
    used = [r for r in rows if not r.get("no_harmful_removal")]
    out = {"strategies": len(rows), "with_a_harmful_removal": len(used)}
    for name, group in (("exploded", [r for r in used if r["exploded"]]),
                        ("not_exploded", [r for r in used if not r["exploded"]])):
        out[name] = {"removed": len(group), "given_back": sum(r["place"] is not None for r in group)}
    shown = sorted(r["shown"] for r in used)
    out["headings_shown_median"] = shown[len(shown) // 2] if shown else None
    return out


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry", action="store_true")
    parser.add_argument("--wait", action="store_true")
    parser.add_argument("--budget", type=int, default=6000)
    args = parser.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    topics = seeded.topics()
    if args.dry:
        counts = [len(removals(item["id"], item["query_lines"])) for _, item in topics]
        print(len(topics), "strategies;", sum(c > 0 for c in counts), "have a heading to try")
        return 0
    commit = seeded.commit()
    if args.wait:
        while not eutils.off_peak(dt.datetime.now(dt.timezone.utc)):
            time.sleep(60)
    out = ROOT / "reports" / "suggest-measure.json"
    rows = json.loads(out.read_text(encoding="utf-8"))["rows"] if out.exists() else []
    done = {r["id"] for r in rows}
    client = seeded.Cached(budget=args.budget)
    for _, item in topics:
        if item["id"] in done:
            continue
        try:
            rows.append(measure_topic(client, item))
        except eutils.BudgetExhausted as error:
            print("stopped:", error, flush=True)
            break
        except eutils.PubMedError as error:
            print(item["id"], "failed:", error, flush=True)
            continue
        seeded.write(out, {"protocol": "docs/suggest-protocol.md", "code_commit": commit,
                           "date": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
                           "summary": summarise(rows), "rows": rows})
        print(item["id"], client.used, flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
