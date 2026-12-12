"""Do the word suggestions give back a word that was taken out? docs/words-protocol.md.

    python scripts/words_measure.py --dry    count strategies with a word to try, offline
    python scripts/words_measure.py --wait   measure on PubMed, off-peak, resumable
"""
import argparse
import datetime as dt
import hashlib
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT)]

import seeded  # noqa: E402
from allsearch import eutils, ovid, words, xray  # noqa: E402

TRIES = 8
NOTHING = "zzqxjvk.ti."  # a word no record holds


def _bare(word):
    return words.stem(word) or word


def _single_word(node):
    """The written word of a one-word term searched in text fields, or None."""
    if isinstance(node, ovid.Term) and node.fields and set(node.fields) <= words.TEXT_FIELDS:
        written = words.written_words(node)
        if len(written) == 1 and written[0] == node.text.lower().strip('"'):
            return written[0]
    return None


def removals(topic, raw):
    """[(changed lines, line number, written word)] in a fixed order."""
    every = [_bare(w) for line in ovid.parse(raw) for t in words.terms(line.node)
             for w in words.written_words(t)]
    out = []
    for line in seeded.eligible(raw):
        options = []
        if _single_word(line.node):
            options.append((NOTHING, _single_word(line.node)))
        else:
            parts, label, bracketed = seeded._split_top(line.text)
            for i, part in enumerate(parts):
                node = ovid.parse_line(part.strip() + (label if bracketed else ""), 1).node
                if _single_word(node):
                    options.append((seeded._join_terms(parts[:i] + parts[i + 1:], label, bracketed),
                                    _single_word(node)))
        for text, word in options:
            if every.count(_bare(word)) != 1:
                continue
            changed = list(raw)
            changed[line.number - 1] = text
            if not seeded.refusal(changed):
                out.append((changed, line.number, word))
    out.sort(key=lambda o: hashlib.sha256(f"{topic}:{o[1]}:{o[2]}".encode()).hexdigest())
    return out


def given_back(found, word):
    """(suggested words the removed term matches, words shown)."""
    shown = [w for _, _, forms in found for w, _, _ in forms]
    return sorted({w for w in shown if words.pattern(word).fullmatch(w)}), len(shown)


def measure_topic(client, item):
    raw = item["query_lines"]
    _, found, _ = seeded.searched(client, raw, item["included"])
    tried = 0
    for changed, number, word in removals(item["id"], raw)[:TRIES]:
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
            matched, shown = given_back(words.words(report), word)
            return {"id": item["id"], "line": number, "word": word, "lost": len(found - kept),
                    "known": len(found), "tried": tried, "given_back": matched, "shown": shown}
    return {"id": item["id"], "tried": tried, "no_harmful_removal": True}


def summarise(rows):
    used = [r for r in rows if not r.get("no_harmful_removal")]
    out = {"strategies": len(rows), "with_a_harmful_removal": len(used),
           "given_back": sum(bool(r["given_back"]) for r in used)}
    for name, group in (("truncated", [r for r in used if words.stem(r["word"]) != r["word"]]),
                        ("untruncated", [r for r in used if words.stem(r["word"]) == r["word"]])):
        out[name] = {"removed": len(group), "given_back": sum(bool(r["given_back"]) for r in group)}
    shown = sorted(r["shown"] for r in used)
    out["words_shown_median"] = shown[len(shown) // 2] if shown else None
    return out


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry", action="store_true")
    parser.add_argument("--wait", action="store_true")
    parser.add_argument("--budget", type=int, default=6000)
    parser.add_argument("--out", default="words-measure.json")
    args = parser.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    topics = seeded.topics()
    if args.dry:
        counts = [len(removals(item["id"], item["query_lines"])) for _, item in topics]
        print(len(topics), "strategies;", sum(c > 0 for c in counts), "have a word to try")
        return 0
    commit = seeded.commit()
    if args.wait:
        while not eutils.off_peak(dt.datetime.now(dt.timezone.utc)):
            time.sleep(60)
    out = ROOT / "reports" / args.out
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
        seeded.write(out, {"protocol": "docs/words-protocol.md", "code_commit": commit,
                           "date": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
                           "summary": summarise(rows), "rows": rows})
        print(item["id"], client.used, flush=True)
    print(json.dumps(summarise(rows)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
