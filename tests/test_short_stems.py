"""Stems too short for PubMed: spelled out only where the search would otherwise fail."""
import pytest

from allsearch import pubmed

LOSS = "may lose records"


def translate(*lines):
    query, notes = pubmed.translate(list(lines))
    return query, [n for n in notes if n.effect == LOSS]


@pytest.mark.parametrize("line", ["boy*.tw.", "boy$.tw.", "boy:.tw."])
def test_three_letter_stem_is_spelled_out_and_marked(line):
    query, loss = translate(line)
    assert query == "(boy[tiab] OR boys[tiab] OR boyes[tiab])"
    assert loss and "boy" in loss[0].text


def test_inside_an_or_the_other_terms_remain():
    query, loss = translate("(HPV* or papilloma*).tw.")
    assert "HPVs[tiab]" in query and "papilloma*[tiab]" in query and loss


@pytest.mark.parametrize("line", ["ab*.tw.", "a*.tw."])
def test_two_letters_or_fewer_still_refuse(line):
    with pytest.raises(pubmed.Untranslatable):
        pubmed.translate([line])


def test_where_leaving_the_word_out_only_widens_it_is_still_left_out():
    # A phrase with such a stem is now searched exactly (test_short_phrases.py).
    for line in ("(boy* adj3 school*).tw.", "((boy* or girls) adj3 school*).tw."):
        query, loss = translate(line)
        assert "boys" not in query and "school*" in query and not loss


def test_an_excluded_short_stem_is_not_spelled_out():
    query, loss = translate("asthma.ti.", "boy*.ti.", "1 not 2")
    assert query == "asthma[ti]" and not loss


def test_limited_truncation_of_a_short_stem_is_spelled_out_too():
    query, loss = translate("boy$1.tw.")
    assert "boys[tiab]" in query and loss
