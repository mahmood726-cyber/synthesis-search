"""The two published searches over the wildcard limit. docs/wildcard-limit-protocol.md.

    python scripts/wildcard_limit_measure.py <published data folder> [<second folder>]

Writes reports/wildcard-limit.json. About 20 PubMed requests.
"""
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tests"), str(ROOT / "scripts")]

import seeded  # noqa: E402
from test_shrink import assert_same_meaning  # noqa: E402
from allsearch import eutils, ovid, pubmed, shrink  # noqa: E402

REVIEWS = ("PMC10463554", "PMC9631864")
JS = ("import {shorter} from './js/shrink.js';let s='';process.stdin.on('data',d=>s+=d);"
      "process.stdin.on('end',()=>process.stdout.write(shorter(s)));")


def main(folders):
    every = {r["id"]: r for f in folders
             for r in json.loads((Path(f) / "reviews.json").read_text(encoding="utf-8"))}
    client, out = eutils.PubMed(budget=80), []
    for name in REVIEWS:
        review = every[name]
        compiler = pubmed.Compiler(ovid.parse(review["query_lines"]))
        compiler.compact = True
        limit, pubmed.MAX_TRUNCATED = pubmed.MAX_TRUNCATED, 10**9
        query = compiler.query()
        pubmed.MAX_TRUNCATED = limit
        rewritten = shrink.shorter(query)
        assert_same_meaning(query, rewritten)
        js = subprocess.run(["node", "--input-type=module", "-e", JS], input=query, cwd=ROOT, check=True,
                            capture_output=True, text=True, encoding="utf-8").stdout
        entry = {"id": name, "wildcards_before": query.count("*"), "wildcards_after": rewritten.count("*"),
                 "same_meaning": True, "javascript_identical": js == rewritten,
                 "refused": seeded.refusal(review["query_lines"])}
        if not entry["refused"]:
            records, found, _ = seeded.searched(client, review["query_lines"], review["included"])
            entry.update(records=records, listed=len(review["included"]), found=len(found),
                         in_pubmed=len(client.matching(None, review["included"])))
        print(entry)
        out.append(entry)
    (ROOT / "reports" / "wildcard-limit.json").write_text(
        json.dumps({"requests": client.used, "reviews": out}, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main(sys.argv[1:])
