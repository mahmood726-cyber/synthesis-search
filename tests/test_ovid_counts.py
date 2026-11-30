"""Comparing printed Ovid counts with PubMed. Synthetic data only."""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "tests")]
import ovid_counts  # noqa: E402
from test_xray import STRATEGY, client  # noqa: E402


def test_each_line_is_compared_with_its_printed_count():
    printed = [f"{n} {line} ({n * 1000:,})" for n, line in enumerate(STRATEGY, 1)]
    seen = []
    pubmed = client()
    search = pubmed.search

    def spy(term, retmax=0):
        seen.append(term)
        return search(term.split(') AND ("1800')[0].removeprefix("("), retmax) \
            if '[edat]' in term else search(term, retmax)
    pubmed.search = spy
    rows = ovid_counts.compare(printed, pubmed, "2022/09/30")
    assert [r["ovid"] for r in rows] == [n * 1000 for n in range(1, len(STRATEGY) + 1)]
    assert sum('"2022/09/30"[edat]' in term for term in seen) == len(STRATEGY)
    total = ovid_counts.totals(rows)
    assert total["lines"] == len(STRATEGY) and total["final_ovid"] == len(STRATEGY) * 1000


def test_a_line_without_a_count_is_an_error():
    with pytest.raises(ValueError, match="line 2"):
        ovid_counts.printed_counts(["a.ti. (4)", "b.ti.", "1 and 2 (1)"])
