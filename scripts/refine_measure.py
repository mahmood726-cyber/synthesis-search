"""What does applying Ovid's word rules locally remove, and what does it wrongly remove?

For seen strategies only. Takes the translated search up to the estimated search date,
reads those records, applies allsearch/refine.py and compares with the original result.
Records are cached, so the rules can be changed and measured again without requests.
A run of more than 100 requests is refused outside NCBI's quiet hours.

    python scripts/refine_measure.py CD010526 CD006715
    python scripts/refine_measure.py all --budget 3000
    python scripts/refine_measure.py --offline CD010526
    python scripts/refine_measure.py --offline --assume tw,kf CD010526

By default a word absent from a record removes it only for ".ti." and ".ab." (and ".mp."
for a word without a digit); ".tw.", ".kf." and the other labels never remove, because the
fields Ovid searches for them were not checked. --assume treats the listed labels as
sources of certain absence (".tw." as title plus abstract, ".kf." as the author keywords):
ASSUMPTIONS, written to reports/refine-assumed.json instead.
"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]

import benchmark  # noqa: E402
import heldout_dta  # noqa: E402
import openalex_sample  # noqa: E402
from allsearch import eutils, ovid, pubmed, refine, stats  # noqa: E402
from fidelity import code_commit  # noqa: E402  (scripts/fidelity.py)

CACHE = ROOT / "data" / "raw" / "refine"
OUT = ROOT / "reports" / "refine.json"
MOST = 10_000  # PubMed lists no more identifiers than this for one search


def load():
    """{topic id: (set name, benchmark data, topic, saved measurement)} for seen strategies."""
    found = {}
    for name, bench, report in openalex_sample.SETS:
        data = json.loads((ROOT / "data" / "benchmark" / f"{bench}.json").read_text("utf-8"))
        rows = json.loads((ROOT / "reports" / f"{report}.json").read_text("utf-8"))["topics"]
        saved = {r["id"]: r for r in rows}
        for topic in data["topics"]:
            found[topic["id"]] = (name, data, topic, saved.get(topic["id"]) or {})
    return found


def conditions(lines, mesh):
    """{condition: PubMed text} for what only PubMed can judge and can be written."""
    out = {}
    for node in refine.lookups(lines):
        try:
            out[node] = pubmed.Compiler(lines, **mesh).query(node=node, line=len(lines))
        except pubmed.Untranslatable:
            continue  # stays unknown, so it removes nothing
    return out


def score(lines, listed, found, records, available, answers=None):
    """Figures before and after the rules. listed: results to the search date."""
    kept = set(refine.split(lines, sorted(set(listed) | set(found), key=int), records,
                            answers=answers, asked=set(listed))[0])
    retained = set(found) & kept
    return {
        "records_before": len(set(listed)), "records_after": len(set(listed) & kept),
        "retrieved_before": len(set(found)), "retrieved_after": len(retained),
        "share_before": len(set(found)) / available, "share_after": len(retained) / available,
        "widening_before": len(set(listed)) / available,
        "widening_after": len(set(listed) & kept) / available,
        "originals_removed": sorted(set(found) - kept, key=int),
    }


def passes(share, widening):
    """The agreed per-strategy limits."""
    return share >= 0.99 and widening <= 2


def wanted_topics(names, seen):
    """The topics asked for; "all" is every one with a saved measurement, smallest first."""
    if names != ["all"]:
        return names
    run = [(s[3]["records_to_cutoff"] or 0, ident) for ident, s in seen.items()
           if s[3].get("status") == "run" and s[3].get("records_to_cutoff") is not None]
    return [ident for count, ident in sorted(run) if count <= MOST]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("topics", nargs="+")
    parser.add_argument("--offline", action="store_true", help="use cached records only")
    parser.add_argument("--budget", type=int, default=100)
    parser.add_argument("--assume", default="", metavar="LABELS",
                        help='labels to trust for absence, e.g. "tw,kf" (assumptions)')
    args = parser.parse_args(argv)
    global OUT
    assumed = [label for label in args.assume.lower().split(",") if label]
    if assumed:
        refine.STRICT = (*refine.STRICT, *assumed)
        OUT = ROOT / "reports" / "refine-assumed.json"
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    seen = load()
    repo = ROOT / "data" / "external" / "clef-tar"
    done = json.loads(OUT.read_text("utf-8")) if OUT.exists() else {}
    CACHE.mkdir(parents=True, exist_ok=True)
    try:
        client = None if args.offline else eutils.PubMed(budget=args.budget)
        for ident in wanted_topics(args.topics, seen):
            try:
                if ident not in seen:
                    raise ValueError(f"{ident} is not among the seen strategies")
                name, data, topic, saved = seen[ident]
                lines = ovid.parse(topic["query_lines"])
                query = pubmed.translate(topic["query_lines"], **saved.get("mesh", {}))[0]
                digest = stats.digest([query])
                if saved.get("status") != "run" or saved.get("query_sha256") != digest:
                    print(ident, "skipped: no saved measurement of this exact query")
                    continue
                # The cached records, original results and answers hold only for this query,
                # this search date and these lost originals.
                cache_key = stats.digest([query, saved["cutoff"],
                                          json.dumps(sorted(saved["lost"], key=int))])
                path = CACHE / f"{ident}.json"
                cache = json.loads(path.read_text("utf-8")) if path.exists() else {}
                if cache.get("key") != cache_key:
                    cache = {}
                    if client is None:
                        print(ident, "skipped: nothing cached for this query")
                        continue
                    dated = f'({query}) AND ("1800/01/01"[edat] : "{saved["cutoff"]}"[edat])'
                    count, listed = client.search(dated, retmax=MOST)
                    if count != len(listed):
                        print(ident, f"skipped: {count:,} records, more than PubMed lists")
                        continue
                    originals = (heldout_dta.originals(repo, data) if name == "dta" else
                                 benchmark.original_results(repo, data["commit"], data["split"]))
                    found = sorted(set(originals[ident]) - set(saved["lost"]), key=int)
                    wanted = sorted(set(listed) | set(found), key=int)
                    records = client.texts(wanted)
                    # Originals PubMed no longer holds were never retrieved.
                    found = [p for p in found if p in records]
                    cache = {"key": cache_key, "query_sha256": digest, "listed": listed,
                             "found": found, "records": records}
                    path.write_text(json.dumps(cache), encoding="utf-8")
                available = saved["original"] - saved["no_longer_in_pubmed"]
                asked = conditions(lines, saved.get("mesh", {}))
                told = cache.setdefault("answers", {})
                for text in asked.values():
                    if text not in told and client is not None:
                        dated = (f'({query}) AND ("1800/01/01"[edat] : "{saved["cutoff"]}"[edat]) '
                                 f'AND ({text})')
                        count, ids = client.search(dated, retmax=MOST)
                        if count != len(ids):
                            raise ValueError(f"{ident}: an answer longer than PubMed lists")
                        told[text] = ids
                        path.write_text(json.dumps(cache), encoding="utf-8")
                answers = {node: set(told[text]) for node, text in asked.items() if text in told}
                row = score(lines, cache["listed"], cache["found"], cache["records"], available,
                            answers)
                row["conditions"] = f"{len(answers)} of {len(refine.lookups(lines))}"
                row["code_commit"] = code_commit()
                row["assumes"] = assumed
                row["passed_before"] = passes(row["share_before"], row["widening_before"])
                row["passes_after"] = passes(row["share_after"], row["widening_after"])
                included = set(topic["included"]) & set(cache["found"])
                row["included_removed"] = sorted(included & set(row["originals_removed"]), key=int)
                done[ident] = row
                OUT.write_text(json.dumps(done, indent=1) + "\n", encoding="utf-8", newline="\n")
                print(ident, f"records {row['records_before']:,} -> {row['records_after']:,}",
                      f"| times {row['widening_before']:.2f} -> {row['widening_after']:.2f}",
                      f"| kept of originals {row['share_before']:.4f} -> {row['share_after']:.4f}",
                      f"| originals removed {len(row['originals_removed'])}",
                      f"| included removed {len(row['included_removed'])}", flush=True)
            except eutils.BudgetExhausted:
                raise
            except (ValueError, RuntimeError, KeyError) as error:
                print(f"{ident} error: {error}", flush=True)
                if __import__("os").environ.get("REFINE_TRACE"):
                    __import__("traceback").print_exc()
    except (ValueError, RuntimeError, OSError, KeyError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    if client:
        print("PubMed requests", client.used)
    return 0


if __name__ == "__main__":
    sys.exit(main())
