"""Development experiment: which narrower translations keep the original records?

Variants subclass the translator; nothing in the project changes. Only topics already
scored are used (sealed topics are in none of these files). Usage: breadth.py short humans wild all
The saved summary is reports/breadth-experiment.json.
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]
import benchmark  # noqa: E402
import heldout_dta  # noqa: E402
from allsearch import eutils, ovid, pubmed, stats  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
SETS = {"dev": ("clef2019-intervention-dev", "fidelity-dev"),
        "testing": ("clef2019-intervention-heldout", "fidelity-testing-after"),
        "dta": ("clef2019-dta-heldout", "fidelity-dta-after")}
BASE = pubmed.Compiler
SPECIAL = {"pt", "sh", "fs", "xs", "ed", "rn"}


def variant(mode):
    class Variant(BASE):
        def term(self, node, wanted, line):
            fields = set(node.fields) or {"mp"}
            mixed = "ti" in fields and fields <= {"ti", "kw", "kf"} and fields != {"ti"}
            if mode != "humans" and wanted and not fields & SPECIAL and not mixed:
                text = re.sub(r"[(){}]", " ", pubmed.clean(node.text))
                words = [re.sub(r":$", "*", w) for w in text.split()]
                joined = " ".join(words).replace("$", "*")
                plain = all(re.fullmatch(r"[^*$?#:=!@^|~\\<>;%]+[*$]?", w) for w in words)
                stems = [len(w) - 1 for w in words if w[-1:] in "*$"]
                if len(words) > 1 and plain and all(s >= 3 for s in stems):
                    take = {"short": 3 in stems, "wild": bool(stems), "all": True}[mode]
                    if take:
                        tag = self.tag(fields, wanted, line)
                        if tag in ("all", "ot", "tiab", "ti") and (
                                stems or tag in ("all", "ot")):
                            self.note(line, "may differ", f"phrase searched exactly: {joined}")
                            return f'"{joined}"[{tag}]'
            return super().term(node, wanted, line)

        def compile(self, node, wanted, line):
            if (mode == "humans" and wanted and isinstance(node, ovid.UnsupportedLimit)
                    and node.text.strip().lower() == "humans"):
                child = super().compile(node.child, wanted, line)
                if child is pubmed.ALL or child is pubmed.NONE:
                    return child
                return f'({child} AND "humans"[mh])'
            return super().compile(node, wanted, line)
    return Variant


def translate(compiler, lines, mesh):
    pubmed.Compiler = compiler
    try:
        return pubmed.translate(lines, **mesh)[0]
    except pubmed.Untranslatable:
        return None
    finally:
        pubmed.Compiler = BASE


def main(modes):
    repo = ROOT / "data" / "external" / "clef-tar"
    client = eutils.PubMed(budget=2500)
    out = ROOT / "data" / "raw" / "breadth.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    saved = json.loads(out.read_text("utf-8")) if out.exists() else {}
    for set_name, (bench, report) in SETS.items():
        data = json.loads((ROOT / "data" / "benchmark" / f"{bench}.json").read_text("utf-8"))
        rows = {r["id"]: r for r in json.loads(
            (ROOT / "reports" / f"{report}.json").read_text("utf-8"))["topics"]}
        originals = (heldout_dta.originals(repo, data) if set_name == "dta" else
                     benchmark.original_results(repo, data["commit"], data["split"]))
        for topic in data["topics"]:
            name, row = topic["id"], rows.get(topic["id"])
            if not row or row["status"] != "run" or not row.get("cutoff"):
                continue
            mesh = row.get("mesh", {})
            base_query = translate(BASE, topic["query_lines"], mesh)
            for mode in modes:
                query = translate(variant(mode), topic["query_lines"], mesh)
                if query is None or base_query is None or query == base_query:
                    continue
                ids = sorted(set(originals[name]), key=int)
                included = set(topic["included"])

                def measure(text, key):
                    if key in saved:
                        return saved[key]
                    found = client.matching(text, ids, size=500)
                    count = client.search(
                        f'({text}) AND ("1800/01/01"[edat] : "{row["cutoff"]}"[edat])')[0]
                    saved[key] = {"found": sorted(found), "records": count,
                                  "included": len(included & found)}
                    out.write_text(json.dumps(saved), encoding="utf-8")
                    return saved[key]

                before = measure(base_query, f"{set_name} {name} base {stats.digest([base_query])}")
                client.warnings.clear()
                after = measure(query, f"{set_name} {name} {mode} {stats.digest([query])}")
                missing = len(set(before["found"]) - set(after["found"]))
                available = row["original"] - row["no_longer_in_pubmed"]
                unknown = sum(k == "quotedphrasesnotfound" for k, _ in client.warnings)
                print(f"{mode:6} {set_name:7} {name} newly lost {missing:>5} of "
                      f"{len(before['found']):>5} | widening {before['records'] / available:8.2f}"
                      f" -> {after['records'] / available:8.2f} | included "
                      f"{before['included']} -> {after['included']} | phrases unknown {unknown}",
                      flush=True)
    print("requests", client.used)


if __name__ == "__main__":
    main(sys.argv[1:])
