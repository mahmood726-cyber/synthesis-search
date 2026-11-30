"""Faults the supplementary-file strategies showed, fixed afterwards (development)."""
import sys
from pathlib import Path

import pytest

from allsearch import inputs, pubmed, web

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import cardiology  # noqa: E402


def query(*lines):
    return pubmed.translate(list(lines))


def test_an_author_is_searched_as_person_or_group():
    translated, notes = query('"DECODE Study Group".au.')
    assert translated == '("DECODE Study Group"[au] OR "DECODE Study Group"[cn])'
    assert any(n.effect == "may differ" for n in notes)
    assert query("asthma.ti.", "smith j.au.", "1 not 2")[0] == "asthma[ti]"


@pytest.mark.parametrize("line", ["smith$.au.", "smith.au,ti."])
def test_what_an_author_field_cannot_do_is_refused(line):
    with pytest.raises(pubmed.Untranslatable):
        query(line)


def test_a_substance_name_field_widens_to_all_fields():
    translated, notes = query("statin*.ti,ab,nm,kf.")
    assert translated == "statin*[all]" and any(n.effect == "may differ" for n in notes)


def test_a_question_mark_after_three_letters_is_spelled_out():
    translated, _ = query("lip?em*.ti.")
    assert "lipem*[ti]" in translated and "lipaem*[ti]" in translated


def test_a_note_line_in_a_numbered_strategy_is_left_out_and_said():
    text = "1 asthma.ti.\n2 child.ti.\n[We chose not to explode]\n3 1 and 2"
    assert inputs.strategy_lines(text) == ["asthma.ti.", "child.ti.", "1 and 2"]
    assert inputs.notes_removed(text) == 1
    assert "left out" in web.counts_note(0, 1)


def test_a_note_line_without_numbering_is_still_refused():
    text = "asthma.ti.\n[a note]\nchild.ti.\n1 and 2"
    assert inputs.notes_removed(text) == 0
    with pytest.raises(pubmed.Untranslatable):
        pubmed.translate(inputs.strategy_lines(text))


def test_the_reader_passes_over_notes_between_numbered_lines():
    lines = ["Ovid MEDLINE", "1 asthma.ti.", "2 child.ti.", "[a note]", "3 mice.ti.",
             "4 or/1-3"]
    (before, run), = cardiology.strategy_parts(lines)
    assert run == [lines[1], lines[2], lines[4], lines[5]] and before == ["Ovid MEDLINE"]


@pytest.mark.parametrize("line", ["?.ti.", "a?.ti.", "9?5.ti.", "#.ti."])
def test_a_wildcard_with_too_few_letters_is_never_spelled_into_nonsense(line):
    try:
        translated, _ = query(line)
    except pubmed.Untranslatable:
        return
    assert not translated.startswith(("(", "[")) and "[ti]" in translated


def test_a_lone_question_mark_in_a_phrase_leaves_no_empty_term():
    translated, _ = query("(HGF ?).ti,ab.")
    assert "([tiab]" not in translated and " [tiab]" not in translated
