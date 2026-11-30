"""Syntax the translator does not know must never reach PubMed as ordinary words."""
import pytest

from allsearch import ovid, pubmed


def translate(line):
    return pubmed.translate([line])[0]


def test_colon_is_truncation():
    assert translate("random:.tw.") == "random*[tiab]"
    assert translate("(random: or placebo).tw.") == "(random*[tiab] OR placebo[tiab])"


def test_exploded_floating_subheading():
    query, notes = pubmed.translate(["tu.xs."])
    assert query == '"therapeutic use"[sh]'
    assert any("subheading" in n.text for n in notes)


def test_field_labels_are_read_in_either_case():
    assert translate("heparin.TW.") == "heparin[tiab]"


@pytest.mark.parametrize("line", [
    "heparin.in.",                      # a real Ovid field we do not translate
    "heparin.in,ti.",
    "heparin.ti,ab,cn.",
    "heparin.ti,ab, cn.",
    '"low molecular weight".ox.',
    "(heparin or warfarin).ax.",
])
def test_unknown_field_labels_refuse(line):
    parsed = ovid.parse([line])[0]
    assert "field label" in parsed.error
    with pytest.raises(pubmed.Untranslatable):
        pubmed.translate([line])


@pytest.mark.parametrize("line", ["a:bcdef.tw.", "heparin=warfarin.tw.", "heparin!.tw."])
def test_unknown_symbols_refuse(line):
    with pytest.raises(pubmed.Untranslatable):
        pubmed.translate([line])


def test_unknown_symbol_in_an_exclusion_narrows_it_and_says_so():
    query, notes = pubmed.translate(["asthma.ti.", "heparin=x.ti.", "1 not 2"])
    assert query == "asthma[ti]"
    assert any(n.effect == "exclusion narrowed" for n in notes)


@pytest.mark.parametrize("line", ["e.coli.tw.", "i.v..tw.", "1.5.tw.", "covid-19.tw."])
def test_ordinary_dots_are_not_field_labels(line):
    assert ovid.parse([line])[0].error == ""
