"""Measure a translator variant against the current translator on development topics. NOT a test of unseen data.

Protocol: docs/variants-protocol.md (written and committed before any request is sent).

    python scripts/variants.py --variant tw --dry        list the topics whose query changes (no requests)
    python scripts/variants.py --variant tw --wait       measure both arms, off-peak

The variant is applied by wrapping Compiler.tag in this process only; nothing in allsearch/ changes.
Only topics from the development and former held-out intervention sets and the former DTA held-out set are
used. The sealed set is never read.
"""
import argparse
import datetime as dt
import json
import statistics
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]

import benchmark  # noqa: E402
from allsearch import eutils, fidelity, ovid, pubmed, stats  # noqa: E402

FILES = ("clef2019-intervention-dev.json", "clef2019-intervention-heldout.json", "clef2019-dta-heldout.json")
VARIANTS = {
    # name: which Ovid fields change, and what they become (PubMed tag)
    "tw": {"tw": "tw"},                                  # .tw. searched as [tw] instead of [tiab]
    "union": {},   # .tw,ot. searched as [tiab] OR [ot]; heading-word and substance-name fields are not searched
    "fields": {},  # combinations such as .tw,ot. or .ti,ab,hw. searched as [tiab], not [all]
}
_original_tag = pubmed.Compiler.tag
_active = {"variant": None}


def _tag(self, fields, wanted, line):
    result = _original_tag(self, fields, wanted, line)
    name = _active["variant"]
    if not name or not wanted:
        return result
    if name == "tw" and "tw" in fields and result == "tiab":
        return "tw"
    if (name == "fields" and result == "all" and fields & {"ot", "hw", "nm"} and not fields & {"mp", "af"}
            and fields <= {"ti", "ab", "tw", "ot", "hw", "nm", "kf", "kw"}):
        return "tiab"
    return result


pubmed.Compiler.tag = _tag
_original_term = pubmed.Compiler.term
UNION_FIELDS = {"ti", "ab", "tw", "ot", "hw", "nm", "kf", "kw"}


def _term(self, node, wanted, line):
    if _active["variant"] == "union" and wanted and isinstance(node, ovid.Term):
        f = set(node.fields or ())
        if f & {"ot", "hw", "nm"} and not f & {"mp", "af"} and f <= UNION_FIELDS:
            text = tuple(sorted(f - {"ot", "hw", "nm"} - {"kf", "kw"}))
            parts = []
            if text:
                parts.append(_original_term(self, ovid.Term(node.text, text), wanted, line))
            if "ot" in f or "kf" in f or "kw" in f:
                parts.append(_original_term(self, ovid.Term(node.text, ("kf",)), wanted, line))
            if parts:
                return self.boolean("or", parts, line) if len(parts) > 1 else parts[0]
    return _original_term(self, node, wanted, line)


pubmed.Compiler.term = _term


def translated(lines, variant):
    _active["variant"] = variant
    try:
        return pubmed.translate(lines)[0]
    except Exception as error:  # noqa: BLE001 - a refusal is a result
        return f"REFUSED: {error}"
    finally:
        _active["variant"] = None


def topics():
    out = []
    for name in FILES:
        data = json.loads((ROOT / "data" / "benchmark" / name).read_text(encoding="utf-8"))
        for item in data["topics"]:
            out.append((name, data, item))
    return out


def changed(variant):
    return [(n, d, t) for n, d, t in topics()
            if translated(t["query_lines"], None) != translated(t["query_lines"], variant)]


def arm(client, item, pids, variant):
    _active["variant"] = variant
    try:
        return fidelity.measure(item["query_lines"], pids, client, included=item["included"])
    finally:
        _active["variant"] = None


def verdict(rows):
    """The rule fixed in the protocol, applied to the measured topics."""
    base_found = sum(r["base"]["retrieved"] for r in rows)
    var_found = sum(r["variant"]["retrieved"] for r in rows)
    base_inc = sum(r["base"]["included_found"] for r in rows)
    var_inc = sum(r["variant"]["included_found"] for r in rows)
    worse = [r["id"] for r in rows if r["variant"]["retrieved"] < r["base"]["retrieved"]
             or r["variant"]["included_found"] < r["base"]["included_found"]]
    widen = [r["variant"]["records"] / r["base"]["records"] for r in rows if r["base"]["records"]]
    median = statistics.median(widen) if widen else None
    ok = not worse and var_found >= base_found and var_inc >= base_inc and median is not None and median <= 1.10
    top = max(widen) if widen else None
    return {"adopt": ok, "max_record_ratio": top, "topics_worse": worse, "original_found": [base_found, var_found],
            "included_found": [base_inc, var_inc], "median_record_ratio": median}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--variant", required=True, choices=sorted(VARIANTS))
    parser.add_argument("--repo", default=ROOT / "data" / "external" / "clef-tar")
    parser.add_argument("--budget", type=int, default=900)
    parser.add_argument("--dry", action="store_true")
    parser.add_argument("--wait", action="store_true")
    args = parser.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    todo = changed(args.variant)
    print(f"{len(todo)} of {len(topics())} topics change under variant {args.variant!r}", flush=True)
    for name, _, item in todo:
        print(" ", name[9:-5], item["id"], flush=True)
    if args.dry:
        return 0
    if args.wait:
        while not eutils.off_peak(dt.datetime.now(dt.timezone.utc)):
            time.sleep(60)
    out = ROOT / "reports" / f"variants-{args.variant}.json"
    client = eutils.PubMed(budget=args.budget)
    rows = json.loads(out.read_text(encoding="utf-8"))["topics"] if out.exists() else []
    done = {r["id"] for r in rows}
    for name, data, item in todo:
        if item["id"] in done:
            continue
        split = item.get("split", data["split"])
        pids = benchmark.original_results(args.repo, data["commit"], split, only={item["id"]})[item["id"]]
        base, var = arm(client, item, pids, None), arm(client, item, pids, args.variant)
        keep = ("retrieved", "records", "share", "included_found", "included", "widening")
        rows.append({"id": item["id"], "set": name, "base": {k: base.get(k) for k in keep},
                     "variant": {k: var.get(k) for k in keep}})
        result = {"variant": args.variant, "protocol": "docs/variants-protocol.md",
                  "code_commit": fidelity_commit(), "topics": rows, "verdict": verdict(rows),
                  "requests": client.used, "date": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
                  "note": "Development topics only; both arms measured in the same run. Not an unseen test."}
        out.write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8", newline="\n")
        print(item["id"], base.get("share"), var.get("share"), flush=True)
    print(json.dumps(json.loads(out.read_text(encoding="utf-8"))["verdict"]))
    return 0


def fidelity_commit():
    import fidelity as script  # scripts/fidelity.py

    return script.code_commit()


if __name__ == "__main__":
    sys.exit(main())
