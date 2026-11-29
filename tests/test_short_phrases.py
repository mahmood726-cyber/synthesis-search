"""A phrase holding a three-letter stem is searched exactly, and says it may lose records."""
import pytest

from allsearch import pubmed


def query(*lines):
    return pubmed.translate(list(lines))


@pytest.mark.parametrize("line,expected", [
    ('"brain dea*".mp.', '"brain dea*"[all]'),
    ("binge eat$.ti,ab.", '"binge eat*"[tiab]'),
    ('"brain stem dea*".ti.', '"brain stem dea*"[ti]')])
def test_the_short_stem_is_kept_inside_its_phrase(line, expected):
    translated, notes = query(line)
    assert translated == expected
    assert any(n.effect == "may lose records" for n in notes)


@pytest.mark.parametrize("line", [
    "heart fail*.ti,ab.",         # every stem long enough: words joined as before
    "ct* scanning.ti,ab.",        # two letters: not tried on PubMed
    "brain dea$3.ti,ab.",         # limited truncation
    "brain d?a*.ti,ab.",          # another wildcard
])
def test_other_phrases_are_translated_as_before(line):
    translated, notes = query(line)
    assert '"' not in translated
    assert not any(n.effect == "may lose records" for n in notes)


def test_an_excluded_phrase_is_not_narrowed_this_way():
    translated, notes = query("asthma.ti.", "brain dea*.ti,ab.", "1 not 2")
    assert translated == "asthma[ti]"
    assert not any(n.effect == "may lose records" for n in notes)
