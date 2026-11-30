"""Spelled-out truncated words are widened when the query would be too large for PubMed."""
import pytest

from allsearch import pubmed

STEMS = ["alpha", "bravo", "charl", "delta", "echoes", "foxtr", "golfer", "hotel", "india",
         "juliet", "kilos", "limax"]


def strategy(count):
    return ["(" + " or ".join(f"{s}?emia*" for s in STEMS[:count]) + ").ti."]


def test_a_few_such_words_are_spelled_out_as_before():
    query, notes = pubmed.translate(strategy(3))
    assert "alphaaemia*[ti]" in query and query.count("*") > 60
    assert not any("too large" in n.text for n in notes)


def test_too_many_are_widened_to_their_stems_and_said():
    query, notes = pubmed.translate(strategy(12))
    assert query.count("*") == 12 and "alpha*[ti]" in query
    widened = [n for n in notes if "too large" in n.text]
    assert len(widened) == 12 and {n.effect for n in widened} == {"may add records"}


def test_it_applies_when_the_size_comes_from_joining_lines():
    # Neither line is too large alone; joined, they are.
    lines = [strategy(6)[0], "(" + " or ".join(f"{s}?osis*" for s in STEMS[6:]) + ").ti.",
             "1 or 2"]
    assert max(pubmed.translate([line])[0].count("*") for line in lines[:2]) < \
        pubmed.MAX_TRUNCATED
    query, _ = pubmed.translate(lines)
    assert query.count("*") == 12


def test_a_query_that_cannot_be_made_small_enough_is_refused():
    words = " or ".join(f"stem{n}aa*" for n in range(pubmed.MAX_TRUNCATED + 5))
    with pytest.raises(pubmed.Untranslatable, match="truncated words"):
        pubmed.translate([f"({words}).ti."])
