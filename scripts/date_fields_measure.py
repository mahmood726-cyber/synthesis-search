"""Do the three refused reviews now run? docs/date-fields-protocol.md.

    python -X utf8 scripts/date_fields_measure.py <data folder outside the repository>
"""
import json
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT)]

import published_extract  # noqa: E402
import seeded  # noqa: E402
from allsearch import eutils, ovid, pubmed, xray  # noqa: E402

REVIEWS = ("PMC12197409", "PMC10463554", "PMC10233616")
DATE_LINE = re.compile(r"\.(?:(?:yr|dp|ep|dt|dc|ez|ed),?)+\.?\s*$", re.I)


def printed_counts(folder, review):
    """Ovid's record count after each line, where the appendix prints one."""
    root = ET.parse(folder / f"{review}.xml").getroot()
    lines = published_extract.numbered(published_extract.medline_blocks(folder, review[3:], root)[0])
    found = [re.search(r" +\(?(\d[\d,]*)\)?$", line) for line in lines]
    if not lines or sum(map(bool, found)) < 0.9 * len(lines):
        return {}
    return {n: int(f[1].replace(",", "")) for n, f in enumerate(found, 1) if f}


def main(folder):
    folder, client, out = Path(folder), eutils.PubMed(budget=3000), []
    every = {r["id"]: r for r in json.loads((folder / "reviews.json").read_text(encoding="utf-8"))}
    for name in REVIEWS:
        review = every[name]
        raw, printed = review["query_lines"], printed_counts(folder, name)
        entry = {"id": name, "title": review["title"], "listed": len(review["included"]),
                 "refused": seeded.refusal(raw)}
        out.append(entry)
        if not entry["refused"]:
            report = xray.xray(raw, review["included"], client=client)
            if report["status"] != "complete":
                raise SystemExit(f"{name}: {report['incomplete_reason']}")
            entry.update(in_pubmed=report["known"]["in_pubmed"], found=len(report["known"]["found"]),
                         records=report["records"])
        compiler = pubmed.Compiler(ovid.parse(raw))
        entry["counts"] = []
        for number, line in enumerate(raw, 1):
            if number in printed and (DATE_LINE.search(line) or number == len(raw)):
                try:
                    count, _ = client.search(compiler.query(line=number))
                except pubmed.Untranslatable:
                    continue
                entry["counts"].append({"line": number, "text": line, "ovid": printed[number], "pubmed": count})
        print(json.dumps(entry, ensure_ascii=False), flush=True)
    (ROOT / "reports" / "date-fields.json").write_text(json.dumps(
        {"protocol": "docs/date-fields-protocol.md", "code_commit": seeded.commit(), "reviews": out}, indent=1),
        encoding="utf-8")


if __name__ == "__main__":
    main(sys.argv[1])
