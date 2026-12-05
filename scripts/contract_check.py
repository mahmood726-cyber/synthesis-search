"""Score the three held-back tests against the conditions in docs/scoring-contract.md, from saved reports only.

No request is made. For each test, per topic: (1) translated, (2) at least 99% of the original records still in
PubMed retrieved, (3) at most twice as many records as those, up to the estimated search date (the saved
`widening`). A refusal is a failed topic. Writes docs/contract-check.md.   python scripts/contract_check.py
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from allsearch import stats  # noqa: E402

TESTS = (
    # label, report, topics excluded before scoring because they are written in PubMed syntax (from the results docs)
    ("First test (intervention, 28 Nov)", "fidelity-heldout.json", None),
    ("Second test (diagnostic accuracy, 29 Nov)", "fidelity-dta.json", 8),
    ("Sealed test (diagnostic accuracy, 4 Dec)", "fidelity-dta-sealed.json", 6),
)


def score(report):
    topics = json.loads((ROOT / "reports" / report).read_text(encoding="utf-8"))["topics"]
    rows = []
    for t in topics:
        if t.get("status") != "run":
            rows.append((t["id"], False, False, False, None, None))
            continue
        share, wide = t.get("share"), t.get("widening")
        rows.append((t["id"], True, share is not None and share >= 0.99, wide is not None and wide <= 2.0, share, wide))
    return rows


def interval(k, n):
    low, high = stats.exact_interval(k, n)
    return f"{low:.2f} to {high:.2f}"


def main():
    out = ["# The three held-back tests scored against the scoring contract", "",
           "Made by `scripts/contract_check.py` from the saved protocol reports (`reports/fidelity-*.json`); no request is "
           "made. Conditions are those of [scoring-contract.md](scoring-contract.md): 1 translated, 2 at least 99% of the "
           "original records still in PubMed retrieved, 3 at most twice as many records as those. A refusal is a failed "
           "topic. These topics are no longer unseen, so this is a re-reading of old results, not a new test.", "",
           "| Test | Topics scored | Translated | Pass 1+2 | Pass all three | Exact 95% interval for all three | "
           "With the left-out PubMed-syntax topics as failures |", "|---|---|---|---|---|---|---|"]
    detail = []
    for label, report, left_out in TESTS:
        rows = score(report)
        n = len(rows)
        translated = sum(r[1] for r in rows)
        p12 = sum(r[1] and r[2] for r in rows)
        p123 = sum(r[1] and r[2] and r[3] for r in rows)
        itt = "not recorded" if left_out is None else f"{p123} of {n + left_out} ({p123 / (n + left_out):.2f})"
        out.append(f"| {label} | {n} | {translated} | {p12} | {p123} ({p123 / n:.2f}) | {interval(p123, n)} | {itt} |")
        failed3 = [(r[0], r[5]) for r in rows if r[1] and r[2] and not r[3]]
        under = [(r[0], round(r[4], 3)) for r in rows if r[1] and not r[2]]
        detail.append(f"- **{label}**: refused {n - translated}; below 99%: {under or 'none'}; "
                      f"over twice the original records: {[(i, round(w, 1)) for i, w in failed3] or 'none'}.")
    out += ["", "## Which topics fail which condition", ""] + detail
    out += ["", "## Reading this", "",
            "The contract also asks for a count of topics that pass (the smallest number whose exact one-sided 97.5% lower "
            "bound is above the floor 0.70, 34 of 39 for 39 topics) and for no unwarned loss. This table gives the "
            "per-topic pass counts so that the reader can apply those rules; it does not re-judge the earlier verdicts."]
    (ROOT / "docs" / "contract-check.md").write_text("\n".join(out) + "\n", encoding="utf-8", newline="\n")
    print("\n".join(out))


if __name__ == "__main__":
    main()
