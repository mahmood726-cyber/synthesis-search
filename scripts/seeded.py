"""Plant typical mistakes in real strategies and measure whether AllSearch notices them.

Protocol: docs/seeded-protocol.md (committed before measuring).

    python scripts/seeded.py                 without searching (no requests)
    python scripts/seeded.py --search --wait on PubMed, off-peak, resumable

The sealed set is never read.
"""
import argparse
import datetime as dt
import hashlib
import json
import math
import random
import re
import sys
import time
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]

from allsearch import eutils, headings, lint, ovid, pubmed, xray  # noqa: E402

FILES = ("clef2019-intervention-dev.json", "clef2019-intervention-heldout.json",
         "clef2019-dta-heldout.json")
JOIN_LIST = re.compile(r"(?i)^(\s*)(or|and)(\s*/\s*)([\d,\-\s#]+?)(\s*)$")
JOIN_INFIX = re.compile(r"(?i)^\s*#?\d+(?:\s+(?:and|or|not)\s+#?\d+)+\s*$")
WORD = re.compile(r"(?<![A-Za-z.,])[A-Za-z]{6,}(?![A-Za-z])")
LABEL = re.compile(r"(?i)\.(?:ti,\s*ab|ab,\s*ti|tw)\.")


def excluded_lines(lines):
    """Lines that only feed the right-hand side of a NOT."""
    table = {line.number: line for line in lines}
    seen = set()

    def walk(node, wanted):
        if isinstance(node, ovid.Ref):
            if wanted:
                seen.add(node.line)
            walk(table[node.line].node, wanted)
        elif isinstance(node, ovid.Not):
            walk(node.keep, wanted)
            walk(node.drop, False)
        else:
            for child in getattr(node, "parts", ()):
                walk(child, wanted)
            if hasattr(node, "child"):
                walk(node.child, wanted)

    walk(ovid.Ref(len(lines)), True)
    return {line.number for line in lines} - seen


def eligible(raw):
    lines = ovid.parse(raw)
    skip = excluded_lines(lines)
    return [line for line in lines if line.number not in skip]


def swap_letters(word, rng):
    places = [i for i in range(1, len(word) - 2) if word[i].lower() != word[i + 1].lower()]
    if not places:
        return None
    i = rng.choice(places)
    return word[:i] + word[i + 1] + word[i] + word[i + 2:]


def numbers(spec):
    out = []
    for chunk in spec.split(","):
        bounds = [int(b.strip().lstrip("#")) for b in chunk.split("-")]
        out.extend(range(bounds[0], bounds[-1] + 1))
    return out


def _spelling(text, node, rng, kind):
    heading = isinstance(node, ovid.Heading)
    if heading != (kind == "spelling_heading"):
        return []
    if not heading and not isinstance(node, (ovid.Term, ovid.Bool, ovid.Adj)):
        return []
    out = []
    for match in WORD.finditer(text):
        changed = swap_letters(match.group(), rng)
        if changed:
            out.append(text[:match.start()] + changed + text[match.end():])
    return out


def _split_top(text):
    """Alternatives of an OR at the outer level of a line, or [] if not that shape."""
    body, label = text.strip(), ""
    match = re.match(r"^\((.*)\)(\.[a-z]{2}(?:,\s*[a-z]{2})*\.)?$", body, re.I)
    if match:
        body, label = match.group(1), match.group(2) or ""
    depth, quoted, parts, last = 0, False, [], 0
    for found in re.finditer(r'"|\(|\)|\s+or\s+', body, re.I):
        token = found.group()
        if token == '"':
            quoted = not quoted
        elif quoted:
            continue
        elif token == "(":
            depth += 1
        elif token == ")":
            depth -= 1
            if depth < 0:
                return [], label, False
        elif depth == 0:
            parts.append(body[last:found.start()])
            last = found.end()
    parts.append(body[last:])
    return (parts if len(parts) > 1 else []), label, bool(match)


def _join_terms(parts, label, bracketed):
    body = " or ".join(parts)
    return f"({body}){label}" if bracketed else body


def candidates(kind, line, rng):
    """Possible changed texts of one line for one kind of mistake."""
    text, node, number = line.text, line.node, line.number
    listed = JOIN_LIST.match(text)
    infix = JOIN_INFIX.match(text)
    if kind in ("spelling_word", "spelling_heading"):
        return [] if listed or infix or text.strip().lower().startswith("limit") \
            else _spelling(text, node, rng, kind)
    if kind in ("line_left_out", "line_wrong"):
        if listed:
            refs, op = numbers(listed.group(4)), listed.group(2).lower()
        elif infix and not re.search(r"(?i)\bnot\b", text):
            refs = [int(n) for n in re.findall(r"\d+", text)]
            op = re.findall(r"(?i)\b(and|or)\b", text)[0].lower()
        else:
            return []
        out = []
        for i, ref in enumerate(refs):
            if kind == "line_left_out":
                if len(refs) < 3:
                    continue
                changed = refs[:i] + refs[i + 1:]
                out.append(f"{op}/{','.join(map(str, changed))}")
            else:
                for other in range(1, number):
                    if other not in refs:
                        changed = refs[:i] + [other] + refs[i + 1:]
                        out.append(f" {op} ".join(map(str, changed)))
        return out
    if kind in ("or_to_and", "and_to_or"):
        old, new = ("or", "and") if kind == "or_to_and" else ("and", "or")
        if listed and listed.group(2).lower() == old:
            return [f"{new}/{listed.group(4)}"]
        if infix and re.search(rf"(?i)\b{old}\b", text) and not re.search(r"(?i)\bnot\b", text):
            return [re.sub(rf"(?i)\b{old}\b", new, text)]
        return []
    if kind == "explode_dropped":
        return [text[:m.start()] + text[m.end():] for m in re.finditer(r"(?i)\bexp\s+", text)]
    if kind == "truncation_dropped":
        return [text[:m.start()] + text[m.end():]
                for m in re.finditer(r"(?<=[A-Za-z])[*$]", text)]
    if kind == "title_only":
        return [text[:m.start()] + ".ti." + text[m.end():] for m in LABEL.finditer(text)]
    if kind in ("term_left_out", "term_repeated"):
        parts, label, bracketed = _split_top(text)
        if not parts or all(p.strip().lstrip("#").isdigit() for p in parts):
            return []
        if kind == "term_repeated":
            return [_join_terms(parts[:i + 1] + parts[i:], label, bracketed)
                    for i in range(len(parts))]
        return [_join_terms(parts[:i] + parts[i + 1:], label, bracketed)
                for i in range(len(parts))]
    raise ValueError(kind)


KINDS = ("spelling_word", "spelling_heading", "line_left_out", "line_wrong", "or_to_and",
         "and_to_or", "explode_dropped", "truncation_dropped", "title_only", "term_left_out",
         "term_repeated")


def plant(topic, raw, kind):
    """(changed lines, line number) for one mistake, or None if the strategy has no place."""
    seed = hashlib.sha256(f"{topic}:{kind}".encode()).hexdigest()
    rng = random.Random(seed)
    before = ovid.parse(raw)
    options = [(line.number, text) for line in eligible(raw)
               for text in candidates(kind, line, rng)]
    rng.shuffle(options)
    for number, text in options:
        changed = list(raw)
        changed[number - 1] = text
        after = ovid.parse(changed)
        if [(x.node, x.error) for x in after] != [(x.node, x.error) for x in before]:
            return changed, number
    return None


def refusal(raw):
    try:
        pubmed.translate(raw)
    except (pubmed.Untranslatable, ovid.StrategyError) as error:
        return str(error)
    return ""


def warnings_of(raw):
    return Counter((f["line"], f["message"]) for f in lint.lint(raw))


def static(raw, changed):
    """How the checker reacts without searching."""
    if refusal(changed):
        return "refused"
    return "warned" if warnings_of(changed) - warnings_of(raw) else "silent"


def topics():
    out = []
    for name in FILES:
        data = json.loads((ROOT / "data" / "benchmark" / name).read_text(encoding="utf-8"))
        out.extend((name, item) for item in data["topics"] if not refusal(item["query_lines"]))
    return out


def run_static():
    usable = topics()
    rows, alarms = [], Counter()
    for _, item in usable:
        raw = item["query_lines"]
        for message in {re.sub(r"\d+", "N", re.sub(r"'.*'", "'...'", f["message"]))
                        for f in lint.lint(raw)}:
            alarms[message] += 1
        for kind in KINDS:
            planted = plant(item["id"], raw, kind)
            if planted:
                changed, number = planted
                rows.append({"id": item["id"], "kind": kind, "line": number,
                             "before": raw[number - 1], "after": changed[number - 1],
                             "static": static(raw, changed)})
    return {"strategies": len(usable), "rows": rows,
            "warnings_on_unchanged": dict(alarms.most_common())}


def chance(n, lost, k):
    """Chance that at least one of k known studies, drawn from n, is among the lost."""
    if not lost:
        return 0.0
    k = min(k, n)
    return 1 - math.comb(n - lost, k) / math.comb(n, k)


class Cached(eutils.PubMed):
    """Identical requests are sent once: most of a changed query's look-ups repeat."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.replies = {}

    def _call(self, endpoint, params):
        key = (endpoint, json.dumps(params, sort_keys=True))
        if key not in self.replies:
            self.replies[key] = super()._call(endpoint, params)
        return self.replies[key]


def searched(client, raw, among):
    """(records, studies of `among` retrieved, terms PubMed could not find)."""
    client.warnings = {}
    lines = ovid.parse(raw)
    compiler, query, records, _, _ = headings.search(client, lines)
    missing = set(xray.unrecognised(client.warnings, compiler.variants))
    return records, client.matching(query, sorted(among, key=int)), missing


def measure_topic(client, item, rows):
    raw = item["query_lines"]
    records, found, missing = searched(client, raw, item["included"])
    out = []
    for row in rows:
        changed = list(raw)
        changed[row["line"] - 1] = row["after"]
        result = dict(row, base_records=records, n=len(found))
        if row["static"] != "refused":
            try:
                new_records, kept, new_missing = searched(client, changed, found)
            except eutils.BudgetExhausted:
                raise
            except eutils.PubMedError as error:
                result["error"] = str(error)
            else:
                result.update(records=new_records, lost=len(found - kept),
                              unrecognised=sorted(new_missing - missing))
        out.append(result)
    return out


def summarise(rows):
    """By kind: how often each route noticed, overall and among harmful mistakes."""
    out = {}
    for kind in KINDS:
        every = [r for r in rows if r["kind"] == kind]
        measured = [r for r in every if "lost" in r]
        harmful = [r for r in measured if r["lost"]]
        entry = {"planted": len(every),
                 "refused": sum(r["static"] == "refused" for r in every),
                 "warned": sum(r["static"] == "warned" for r in every)}
        if measured:
            entry.update(
                measured=len(measured), harmful=len(harmful),
                pubmed_said=sum(bool(r["unrecognised"]) for r in measured),
                harmful_silent_before_search=sum(r["static"] == "silent" for r in harmful))
            for k in (5, 10, 10 ** 6):
                name = "all" if k > 10 else str(k)
                entry[f"caught_by_{name}_known"] = (
                    sum(chance(r["n"], r["lost"], k) for r in harmful) / len(harmful)
                    if harmful else None)
        out[kind] = entry
    return out


def write(path, result):
    path.write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8", newline="\n")


def commit():
    import fidelity as script  # scripts/fidelity.py

    return script.code_commit()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--search", action="store_true")
    parser.add_argument("--wait", action="store_true")
    parser.add_argument("--budget", type=int, default=8000)
    args = parser.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    plan = run_static()
    stamp = {"protocol": "docs/seeded-protocol.md", "code_commit": commit()}
    if not args.search:
        write(ROOT / "reports" / "seeded-static.json",
              {**stamp, **plan, "summary": summarise(plan["rows"])})
        print(plan["strategies"], "strategies,", len(plan["rows"]), "planted mistakes")
        for kind, entry in summarise(plan["rows"]).items():
            print(f"{kind:20}", entry)
        return 0
    if args.wait:
        while not eutils.off_peak(dt.datetime.now(dt.timezone.utc)):
            time.sleep(60)
    out = ROOT / "reports" / "seeded-search.json"
    rows = json.loads(out.read_text(encoding="utf-8"))["rows"] if out.exists() else []
    done = {r["id"] for r in rows}
    client = Cached(budget=args.budget)
    failed = {}
    for _, item in topics():
        if item["id"] in done:
            continue
        mine = [r for r in plan["rows"] if r["id"] == item["id"]]
        try:
            rows.extend(measure_topic(client, item, mine))
        except eutils.BudgetExhausted as error:
            print("stopped:", error, flush=True)
            break
        except eutils.PubMedError as error:
            failed[item["id"]] = str(error)
            print(item["id"], "failed:", error, flush=True)
            continue
        write(out, {**stamp, "date": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
                    "requests_this_run": client.used, "failed": failed,
                    "summary": summarise(rows), "rows": rows})
        print(item["id"], client.used, flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
