"""Notes in square brackets must never be searched as words."""
import pytest

from allsearch import ovid, pubmed

BASE = ["asthma.ti.", "child.ti."]


@pytest.mark.parametrize("line,expected", [
    ("1 and 2 [Block A AND Block B]", "(asthma[ti] AND child[ti])"),
    ("1 or 2 [Efficacy OR Adverse events]", "(asthma[ti] OR child[ti])"),
    ("or/1-2 [All of block A]", "(asthma[ti] OR child[ti])"),
    ("2 [Children]", "child[ti]"),
])
def test_a_note_after_a_line_combination_is_ignored_and_reported(line, expected):
    lines = [*BASE, line]
    assert pubmed.translate(lines)[0] == expected
    assert any("note ignored" in n for n in ovid.parse(lines)[-1].notes)


def test_subheadings_written_with_spaces():
    query, _ = pubmed.translate(["Methylphenidate/ae, po, to [Adverse Effects, Poisoning]"])
    assert query.count("Methylphenidate/") == 3 and "Poisoning" not in query


def test_a_comma_before_or_is_not_a_subheading():
    node = ovid.parse(["Veins/su, or Arteries/"])[0]
    assert node.error or "or" not in str(node.node.parts[0].subheadings)


@pytest.mark.parametrize("line", [
    "asthma [Block A].ti.",
    "(asthma or wheeze) [Block A]",
    "asthma[tiab]",
])
def test_other_square_brackets_refuse(line):
    with pytest.raises(pubmed.Untranslatable):
        pubmed.translate([line])


def test_brackets_inside_quotes_are_still_a_phrase():
    assert ovid.parse(['exp "clinical trial [publication type]"/'])[0].error == ""
