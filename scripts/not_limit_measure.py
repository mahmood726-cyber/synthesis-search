"""docs/not-limit-protocol.md.

    python -X utf8 scripts/not_limit_measure.py <data folder outside the repository>
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT)]

import seeded  # noqa: E402
from allsearch import eutils, ovid, pubmed, xray  # noqa: E402


def main(folder):
    every = {r["id"]: r for r in json.loads((Path(folder) / "reviews.json").read_text(encoding="utf-8"))}
    client, out = eutils.PubMed(budget=3000), []
    for name in ("PMC10233616", "PMC10463554"):
        review = every[name]
        raw, included = review["query_lines"], review["included"]
        entry = {"id": name, "listed": len(included), "refused": seeded.refusal(raw)}
        out.append(entry)
        if not entry["refused"]:
            report = xray.xray(raw, included, client=client)
            if report["status"] != "complete":
                raise SystemExit(f"{name}: {report['incomplete_reason']}")
            entry.update(in_pubmed=report["known"]["in_pubmed"], found=len(report["known"]["found"]),
                         records=report["records"])
            if name == "PMC10233616":
                compiler = pubmed.Compiler(ovid.parse(raw))
                entry["line_56"] = client.search(compiler.query(line=56))[0]
                entry["line_54_not_english"] = client.search(f"({compiler.query(line=54)}) NOT english[la]")[0]
        print(json.dumps(entry), flush=True)
    (ROOT / "reports" / "not-limit.json").write_text(json.dumps(
        {"protocol": "docs/not-limit-protocol.md", "code_commit": seeded.commit(), "reviews": out}, indent=1),
        encoding="utf-8")


if __name__ == "__main__":
    main(sys.argv[1])
