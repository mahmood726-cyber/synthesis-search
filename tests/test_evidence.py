"""Held-back studies, intervals, receipts and run comparison."""
import json

import pytest

from allsearch import __main__ as cli, inputs
from allsearch import diff, report, stats, xray

from test_xray import SEEDS, STRATEGY, client


@pytest.mark.parametrize("found,total,low,high", [
    # Clopper-Pearson 95% reference values.
    (7, 8, 0.4735, 0.9968),
    (8, 8, 0.6306, 1.0),
    (0, 10, 0.0, 0.3085),
    (5, 10, 0.1871, 0.8129),
])
def test_exact_interval(found, total, low, high):
    got = stats.exact_interval(found, total)
    assert got == pytest.approx((low, high), abs=1e-4)


def test_interval_matches_scipy():
    scipy_stats = pytest.importorskip("scipy.stats")
    for found, total in [(1, 3), (7, 8), (49, 50), (247, 250), (1, 400), (0, 1)]:
        reference = scipy_stats.binomtest(found, total).proportion_ci(method="exact")
        assert stats.exact_interval(found, total) == pytest.approx(
            (reference.low, reference.high), abs=1e-8)


def test_interval_closed_forms():
    assert stats.exact_interval(20, 20)[0] == pytest.approx(0.025 ** (1 / 20), abs=1e-9)
    assert stats.exact_interval(0, 20)[1] == pytest.approx(1 - 0.025 ** (1 / 20), abs=1e-9)


def test_interval_edges():
    assert stats.exact_interval(0, 0) is None
    with pytest.raises(ValueError):
        stats.exact_interval(3, 2)


def test_studies_needed():
    n = stats.needed_without_a_miss(0.95)
    assert n == 72
    assert stats.exact_interval(n, n)[0] >= 0.95 > stats.exact_interval(n - 1, n - 1)[0]


def test_hold_back_is_stable_disjoint_and_order_independent():
    ids = [str(i) for i in range(100, 120)]
    tune, held = stats.hold_back(ids, 0.3)
    assert len(held) == 6 and not set(tune) & set(held) and set(tune) | set(held) == set(ids)
    assert set(stats.hold_back(list(reversed(ids)), 0.3)[1]) == set(held)


@pytest.mark.parametrize("ids,fraction", [(["1"], 0.5), (["1", "2"], 0), (["1", "2"], 1),
                                          (["1", "2", "3"], 0.01)])
def test_hold_back_refuses_nonsense(ids, fraction):
    with pytest.raises(ValueError):
        stats.hold_back(ids, fraction)


def test_held_back_studies_are_counted_but_not_named():
    result = xray.xray(STRATEGY, ["1"], client(), detail=True, held_out=["2", "3"])
    held = result["held_out"]
    assert (held["found"], held["in_pubmed"], held["missed"]) == (1, 2, None)
    assert result["missed"] == [] and result["known"]["found"] == ["1"]
    # The missed held-back PMID must appear nowhere in the saved run or the page.
    assert '"3"' not in json.dumps(result)
    page = report.render(result)
    assert "Held-back studies: 1 of 2 found" in page and "PMID 3<" not in page


def test_reveal_lists_them_and_warns():
    result = xray.xray(STRATEGY, ["1"], client(), held_out=["3"], reveal=True)
    assert result["held_out"]["missed"] == ["3"]
    assert "can no longer test" in report.render(result)


def test_a_study_cannot_be_in_both_sets():
    with pytest.raises(ValueError):
        xray.xray(STRATEGY, ["1"], client(), held_out=["1"])


def test_full_recall_shows_its_uncertainty():
    page = report.render(xray.xray(STRATEGY, ["1", "2"], client()))
    assert "95% interval 16% to 100%" in page
    assert "No studies were held back" in page and "at least 72" in page


def test_receipt():
    result = xray.xray(STRATEGY, SEEDS, client(), line_counts=True)
    receipt = result["receipt"]
    assert receipt["database"]["build"] == "Build-1"
    assert receipt["result_ids"] == ["1", "2", "5"]
    assert receipt["result_sha256"] == stats.digest(["5", "2", "1"])
    assert [c["records"] for c in receipt["line_counts"]] == [4, 1, 5, 4, 1, 3]
    assert "Build-1" in report.render(result)


def test_diff():
    old = xray.xray(STRATEGY, SEEDS, client(), held_out=["5"])
    changed = list(STRATEGY[:-1]) + ["3 not 5"]  # drop the child requirement
    new = xray.xray(changed, SEEDS, client(), held_out=["5"])
    text = diff.diff(old, new)
    assert "strategy changed: yes" in text and "records: 3  ->  4" in text
    assert "records added: 1; removed: 0" in text
    assert "gained: ['3']; lost: []" in text and "held-back studies found: 1 of 1" in text
    other = xray.xray(STRATEGY, ["1"], client())
    assert "not comparable" in diff.diff(old, other)
    with pytest.raises(ValueError):
        diff.diff({}, new)


def test_pmid_file_is_strict(tmp_path):
    good = tmp_path / "good.txt"
    good.write_text("PMID: 123\n456,\n\n", encoding="utf-8")
    assert cli.read_pmids(good) == ["123", "456"]
    bad = tmp_path / "bad.txt"
    bad.write_text("Smith 2019, 123\n", encoding="utf-8")   # the year must not become a PMID
    with pytest.raises(ValueError):
        cli.read_pmids(bad)


def test_pmids_may_be_links_or_share_a_row():
    assert inputs.pmids("21835638, 22762307; 22770692") == ["21835638", "22762307", "22770692"]
    assert inputs.pmids("https://pubmed.ncbi.nlm.nih.gov/22762307/?from=x PMID: 23357523") == ["22762307", "23357523"]
    for wrong in ("21,835,638", "https://doi.org/10.1002/1", "https://pubmed.ncbi.nlm.nih.gov/22762307/figure", "Smith 2012"):
        with pytest.raises(ValueError):
            inputs.pmids(wrong)
