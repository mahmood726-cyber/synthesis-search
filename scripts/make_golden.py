"""Record what the Python translator does on a large set of strategies, for the JavaScript port.

The port (js/) must reproduce this file exactly: the parse tree and error of every line, and for
every line the PubMed query or refusal and the notes. The corpus is every string in the tests that
could be a strategy line, every list of such strings, the saved development strategies, and the
examples; the sealed and held-out sets are NOT used.

    python scripts/make_golden.py            writes js/golden/golden.json
"""
import ast
import dataclasses
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from allsearch import inputs, ovid, pubmed, web  # noqa: E402

OUT = ROOT / "js" / "golden" / "golden.json"
DEV = ROOT / "data" / "benchmark" / "clef2019-intervention-dev.json"
MAX_CHARS = 600
NOTE = "sentinel:skip-file generated test data (a scanner reads the text 'Pids:' + backslash-n as a path); see the script that writes this file"


def dump(node):
    """A parse tree as plain JSON."""
    if node is None:
        return None
    if dataclasses.is_dataclass(node):
        out = {"t": type(node).__name__}
        for f in dataclasses.fields(node):
            out[f.name] = dump(getattr(node, f.name))
        return out
    if isinstance(node, (tuple, list)):
        return [dump(x) for x in node]
    return node


def strings_in_tests():
    singles, lists, texts = set(), [], set()
    for path in sorted((ROOT / "tests").glob("*.py")):
        try:
            tree = ast.parse(path.read_text(encoding="utf-8"))
        except SyntaxError:
            continue
        for node in ast.walk(tree):
            if isinstance(node, ast.Constant) and isinstance(node.value, str):
                text = node.value
                if 1 <= len(text) <= MAX_CHARS:
                    (texts if "\n" in text else singles).add(text)
            elif isinstance(node, (ast.List, ast.Tuple)) and len(node.elts) >= 2:
                if all(isinstance(e, ast.Constant) and isinstance(e.value, str)
                       and 1 <= len(e.value) <= MAX_CHARS and "\n" not in e.value
                       for e in node.elts):
                    lists.append([e.value for e in node.elts])
    return sorted(singles), lists, sorted(texts)


def run_strategy(lines):
    entry = {"lines": lines}
    try:
        parsed = ovid.parse(lines)
    except ovid.StrategyError as error:
        entry["error"] = str(error)
        return entry
    entry["parsed"] = [{"number": l.number, "error": l.error, "notes": l.notes,
                        "node": dump(l.node)} for l in parsed]
    rows = web.translation(lines)
    entry["rows"] = [{"number": r["number"], "query": r["query"], "refused": r["refused"],
                      "notes": [[n.line, n.effect, n.text, n.dropped] for n in r["notes"]]}
                     for r in rows]
    return entry


def run_text(text):
    entry = {"text": text}
    try:
        entry["lines"] = inputs.strategy_lines(text)
    except ValueError as error:
        entry["error"] = str(error)
    entry["counts_removed"] = inputs.counts_removed(text)
    entry["notes_removed"] = inputs.notes_removed(text)
    return entry


def build():
    singles, lists, texts = strings_in_tests()
    strategies = [[s] for s in singles] + lists
    for topic in json.loads(DEV.read_text(encoding="utf-8"))["topics"]:
        strategies.append(topic["query_lines"])
    seen, unique = set(), []
    for lines in strategies:
        key = json.dumps(lines)
        if key not in seen:
            seen.add(key)
            unique.append(lines)
    return {"strategies": [run_strategy(l) for l in unique],
            "texts": [run_text(t) for t in texts]}


if __name__ == "__main__":
    data = build()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    data = {"_note": NOTE, **data}
    OUT.write_text(json.dumps(data, ensure_ascii=False, indent=0), encoding="utf-8")
    ok = sum("rows" in s for s in data["strategies"])
    print(f"{len(data['strategies'])} strategies ({ok} parsed as a whole), "
          f"{len(data['texts'])} multi-line texts, {OUT.stat().st_size / 1e6:.1f} MB")
