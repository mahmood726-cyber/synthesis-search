"""A stray quotation mark must not turn 'or' into part of a phrase (adversarial review 2026-12-04)."""
import pytest

from allsearch import ovid


@pytest.mark.parametrize("line", ['a" or "b.ti,ab.', '" asthma".ti,ab.', '"".ti,ab.', '"asthma ".ti,ab.'])
def test_quotes_around_spaces_are_refused(line):
    row = ovid.parse([line])[0]
    assert row.node is None and "quotation marks" in row.error


def test_ordinary_phrases_still_read():
    assert ovid.parse(['"heart failure".ti,ab.'])[0].node is not None
    assert ovid.parse(['("heart failure" or "cardiac failure").ti,ab.'])[0].node is not None
