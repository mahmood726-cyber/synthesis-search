"""Date limits that cannot be real are refused, not translated into a search that returns nothing (review 2026-12-04)."""
import pytest

from allsearch import ovid


@pytest.mark.parametrize("limit", [
    'limit 1 to yr="2020-2019"', 'limit 1 to yr="0000-9999"',
    'limit 1 to ed="20201301-20201401"', 'limit 1 to ed="20200101-20190101"', 'limit 1 to ed="20200132-20200201"',
])
def test_impossible_limits_are_refused(limit):
    line = ovid.parse(["asthma.ti,ab.", limit])[1]
    assert line.node is None and "possible" in line.error


@pytest.mark.parametrize("limit", [
    'limit 1 to yr="2010-2020"', 'limit 1 to yr="2010-current"', 'limit 1 to ed="20200101-20201231"',
])
def test_possible_limits_still_work(limit):
    line = ovid.parse(["asthma.ti,ab.", limit])[1]
    assert line.node is not None and not line.error
