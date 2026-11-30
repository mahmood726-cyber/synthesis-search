"""Compare PubMed's counts, line by line, with the Ovid counts a review printed.

PubMed is capped at an entry date near the review's search date. Ovid's counts come from
its MEDLINE on that day, so the two are not expected to match exactly.
"""
import argparse
import json
import re
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]

import cardiology  # noqa: E402
import fidelity  # noqa: E402  (scripts/fidelity.py)
from allsearch import eutils, headings, inputs, ovid, pubmed  # noqa: E402

OUT = ROOT / "reports" / "ovid-line-comparison.json"
COUNT = re.compile(r"\(\s*([\d,]+)\s*\)\s*$")


def printed_counts(lines):
    """The count printed on every line, or an error if any line has none."""
    counts = []
    for number, line in enumerate(lines, 1):
        found = COUNT.search(line)
        if not found:
            raise ValueError(f"line {number} prints no count")
        counts.append(int(found.group(1).replace(",", "")))
    return counts


def compare(printed, client, cap):
    counts = printed_counts(printed)
    parsed = ovid.parse(inputs.strategy_lines("\n".join(printed)))
    mesh = headings.search(client, parsed)[4]
    rows = []
    for number, expected in enumerate(counts, 1):
        compiler = pubmed.Compiler(parsed, **mesh)
        query = compiler.query(line=number)
        found = client.search(f'({query}) AND ("1800/01/01"[edat] : "{cap}"[edat])')[0]
        rows.append({"line": number, "ovid": expected, "pubmed": found,
                     "ratio": found / expected if expected else None,
                     "notes": sorted({n.effect for n in compiler.notes if n.line == number})})
    return rows


def totals(rows):
    ratios = [r["ratio"] for r in rows if r["ratio"] is not None]
    return {"lines": len(rows), "median_ratio": statistics.median(ratios) if ratios else None,
            "within_10_percent": sum(0.9 <= x <= 1.1 for x in ratios),
            "below_0_9": sum(x < 0.9 for x in ratios), "above_2": sum(x > 2 for x in ratios),
            "final_ovid": rows[-1]["ovid"], "final_pubmed": rows[-1]["pubmed"]}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pmcid")
    parser.add_argument("cap", help="latest PubMed entry date to count, YYYY/MM/DD")
    parser.add_argument("--budget", type=int, default=100)
    parser.add_argument("--out", type=Path, default=OUT)
    args = parser.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    try:
        if not re.fullmatch(r"\d{4}/\d\d/\d\d", args.cap):
            raise ValueError("give the date as YYYY/MM/DD")
        found = cardiology.read_article(cardiology.fetch(args.pmcid))
        if not found["medline"]:
            raise ValueError("no Ovid MEDLINE strategy found in the article")
        rows = compare(found["medline"][0]["lines"], eutils.PubMed(budget=args.budget), args.cap)
    except (ValueError, RuntimeError, OSError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    result = {"article": args.pmcid, "cap_entry_date": args.cap,
              "code_commit": fidelity.code_commit(), "totals": totals(rows), "lines": rows}
    args.out.write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8", newline="\n")
    for r in rows:
        print(f"{r['line']:>3} {r['ovid']:>11,} {r['pubmed']:>11,} {r['ratio'] or 0:6.2f}")
    print(json.dumps(result["totals"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
