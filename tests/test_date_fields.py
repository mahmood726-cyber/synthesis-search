import pytest

from allsearch import pubmed


def query(*lines):
    return pubmed.translate(list(lines))[0]


def year(tag, y="2021"):
    return f'("{y}/01/01"[{tag}] : "{y}/12/31"[{tag}])'


def test_a_date_list_searches_every_pubmed_date_it_could_be():
    got = str(query("(2021* or 2022*).yr,dp,dt,ep,ez."))
    for tag in ("dp", "epdat", "crdt", "edat"):
        assert year(tag) in got and year(tag, "2022") in got
    assert "[dcom]" not in got


def test_a_single_date_field_and_a_month():
    assert '("2024/02/01"[crdt] : "2024/02/29"[crdt])' in str(query("202402*.dt."))
    assert '("2021/03/15"[epdat] : "2021/03/15"[epdat])' in str(query("20210315.ep."))


def test_an_excluded_date_line_is_left_out():
    got = str(query("asthma.ti.", "2021*.dt.", "1 not 2"))
    assert "2021" not in got and "asthma" in got


def test_plain_years_in_yr_are_unchanged():
    assert str(query("2021.yr.")).count("[dp]") == 2 and "[crdt]" not in str(query("2021.yr."))


@pytest.mark.parametrize("line", ["202113*.dt.", "20210230.dt.", "202103.dt.", "asthma.dt.", "2021*.da.",
                                  "2021*.up.", "2021*.dt,ti."])
def test_what_is_not_a_date_is_refused(line):
    with pytest.raises((pubmed.Untranslatable, pubmed.ovid.StrategyError)):
        query(line)
