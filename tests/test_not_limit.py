import pytest

from allsearch import pubmed


def query(*lines):
    return pubmed.translate(list(lines))[0]


BASE = ["(asthma adj3 child*).ti.", "exp Asthma/th", "1 or 2"]


@pytest.mark.parametrize("limit,tag", [("limit 3 to english language", "english[la]"), ("3 and placebo.ti.", "placebo[ti]")])
def test_a_line_without_its_limited_self_is_the_line_without_the_limit(limit, tag):
    kept = query(*BASE)
    assert query(*BASE, limit, "3 not 4") == f"({kept} NOT {tag})"


def test_through_a_chain_of_limits():
    got = query(*BASE, "limit 3 to english language", "4 and placebo.ti.", "3 not 5")
    assert got == f'({query(*BASE)} NOT (english[la] AND placebo[ti]))'


def test_an_unrelated_line_is_still_translated_as_an_exclusion():
    got = query(*BASE, "2 and placebo.ti.", "3 not 4")
    assert got.startswith(f"({query(*BASE)} NOT (") and "placebo[ti]" in got.split(" NOT ")[1]


def test_excluded_any_date_is_left_out_and_wanted_any_date_is_refused():
    assert query("asthma.ti.", "1 not (1$ or 2$).ed.") == query("asthma.ti.")
    with pytest.raises(pubmed.Untranslatable):
        query("(1$ or 2$).ed.")
