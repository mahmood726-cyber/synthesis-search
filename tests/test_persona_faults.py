"""Faults found by the reviews of 2026-11-30: each searched something other than what was
written, without saying so clearly, or said something misleading."""
import html
import re

import pytest

from allsearch import __main__ as cli
from allsearch import inputs, ovid, pubmed, web

EXCLUDED = ["asthma.ti.", "(child* or paediatric*).ti,ab.", "1 not 2"]
VANISHED = ["(CT$ adj3 MR$).tw.", "Asthma/", "1 and 2"]


def compiled(*lines):
    query, notes = pubmed.translate(list(lines))
    return query, notes


def error(*lines):
    return ovid.parse(list(lines))[-1].error


def page(lines):
    text = html.unescape(re.sub(r"<[^>]+>", " ", web.translation_view(lines)))
    return re.sub(r"\s+", " ", text)


# ---- something left out must be said where it is seen ----------------------

@pytest.mark.parametrize("lines", [
    EXCLUDED,
    ["asthma.ti.", "limit 1 to english language", "1 not 2"],
    VANISHED,
    ["asthma.ti.", "limit 1 to humans"],
    ["hepatitis a.mp."],
    ["brain dea*.tw."],
])
def test_a_search_that_leaves_something_out_is_not_headed_as_fine(lines):
    text = page(lines)
    assert "The strategy can be searched" not in text
    assert "not as it is written" in text


def test_a_dropped_exclusion_is_said_on_the_line_that_excludes():
    query, notes = compiled(*EXCLUDED)
    assert query == "asthma[ti]"
    said = [n for n in notes if n.line == 3]
    assert said and said[0].dropped and "nothing is excluded" in said[0].text


def test_the_page_shows_notes_that_arise_only_when_lines_are_joined():
    text = page(EXCLUDED)
    assert "nothing is excluded" in text and "wider PubMed field left out" in text


def test_a_partly_kept_exclusion_is_not_called_empty():
    _, notes = compiled("asthma.ti.", "(child* or infant.ti.).ti,ab.", "1 not 2")
    assert not any("nothing is excluded" in n.text for n in notes)
    assert any(n.dropped for n in notes)


def test_an_ordinary_search_keeps_its_heading():
    assert "The strategy can be searched" in page(["asthma.ti.", "wheeze.ti.", "1 or 2"])
    assert "The strategy can be searched" in page(["quality of life.mp."])


def test_the_results_page_leads_with_what_was_left_out():
    card = html.unescape(re.sub(r"<[^>]+>", " ", web.left_out_card(web.translation(EXCLUDED))))
    assert "nothing is excluded" in card and "line 3" in card
    assert web.left_out_card(web.translation(["asthma.ti."])) == ""


# ---- words and limits ------------------------------------------------------

@pytest.mark.parametrize("line", ["hepatitis a.mp.", "vitamin a.mp.", "influenza a virus*.tw."])
def test_a_dropped_letter_is_named(line):
    _, notes = compiled(line)
    assert any(n.dropped and "'a'" in n.text for n in notes)


def test_dropping_a_small_word_is_not_raised_as_a_loss():
    _, notes = compiled("quality of life.mp.")
    assert not any(n.dropped for n in notes)


def test_an_excluded_publication_year_removes_nothing_and_says_so():
    query, notes = compiled("asthma.ti.", 'limit 1 to yr="2000 - 2005"', "1 not 2")
    assert query == "asthma[ti]"
    assert any(n.dropped and "publication-year" in n.text for n in notes)


def test_a_wanted_publication_year_is_still_searched():
    query, _ = compiled("asthma.ti.", 'limit 1 to yr="2000 - 2005"')
    assert '"2000/01/01"[dp]' in query


# ---- lines that must be refused --------------------------------------------

@pytest.mark.parametrize("line", [
    "(asthma or wheeze or bronchospasm.tiab.).ti,ab.",
    "asthma.tiab.", "asthma.tiab", "asthma.title.", "asthma.abs.", "asthma.mesh.",
    "asthma.tiab,kw.", "asthma.ti&ab.",
])
def test_a_mistyped_field_label_is_not_searched_as_a_word(line):
    assert "field label not understood" in error(line)


@pytest.mark.parametrize("line", [
    "e.g..tw.", "i.v.tw.", "2.5 mg.tw.", "St. John's wort.tw.", "asthma.ti,ab.",
])
def test_ordinary_dots_are_still_read(line):
    assert not error(line)


@pytest.mark.parametrize("line", [
    "(angioplasty or PCI/ST).tw.", "(IVF/ET or embryo transfer).tw.",
    "(MS/PD or parkinson*).tw.", "(CD4/CD8 or lymphocyte*).tw.",
])
def test_a_slash_in_text_is_not_turned_into_a_subject_heading(line):
    assert "quotation marks" in error(line)


def test_the_quoted_abbreviation_is_searched_as_text():
    query, _ = compiled('(angioplasty or "PCI/ST").tw.')
    assert "[mh" not in query


@pytest.mark.parametrize("line", [
    "is aspirin or clopidogrel better after stroke",
    "how to prevent stroke with or without aspirin",
    "does exercise help depression",
])
def test_a_question_without_a_question_mark_is_refused(line):
    assert "question" in error(line)


@pytest.mark.parametrize("line", ["is.tw.", "does exercise help.tw.", "what if analysis.ti."])
def test_a_labelled_line_is_never_called_a_question(line):
    assert "question" not in error(line)


@pytest.mark.parametrize("line", ["wheez* NEAR child*", "TI asthma OR AB asthma",
                                  "wheez* NEAR/3 child*", "MH asthma"])
def test_another_databases_syntax_is_not_searched_as_words(line):
    assert "another database" in error(line)


def test_pubmed_syntax_is_named():
    assert "PubMed syntax" in error("(asthma[tiab] OR wheez*[tiab]) AND child*[tiab]")


def test_limit_inside_a_combination_is_refused():
    assert "limit" in error("asthma.ti.", "1 not limit 1 to yr=2000-2005")


def test_years_in_brackets_are_explained():
    message = error("(2020 or 2021 or 2022).yr.")
    assert "year" in message


# ---- pasted counts ---------------------------------------------------------

def test_ovid_counts_in_a_tabbed_column_are_removed():
    text = "1\texp Asthma/\t153210\n2\tasthma*.ti.\t98,001\n3\t1 or 2\t170,002"
    assert inputs.strategy_lines(text) == ["exp Asthma/", "asthma*.ti.", "1 or 2"]
    assert inputs.counts_removed(text) == 3


def test_counts_on_only_some_lines_are_not_removed():
    text = "1\texp Asthma/\t153210\n2\tasthma*.ti.\n3\t1 or 2\t170,002"
    assert inputs.counts_removed(text) == 0


@pytest.mark.parametrize("line", ["1 AND# 2", "1 or* 2"])
def test_a_damaged_operator_is_not_searched_as_a_word(line):
    assert "operator" in error("asthma.ti.", "wheeze.ti.", line)


# ---- the command line -------------------------------------------------------

def write(tmp_path, data):
    path = tmp_path / "s.txt"
    path.write_bytes(data)
    return str(path)


@pytest.mark.parametrize("data", [
    "asthma.ti.\n".encode("utf-16"), "asthma.ti.\n".encode("utf-8-sig"),
])
def test_a_strategy_file_saved_as_unicode_is_read(tmp_path, capsys, data):
    assert cli.main(["translate", "--strategy", write(tmp_path, data)]) == 0
    assert "asthma[ti]" in capsys.readouterr().out


def test_a_file_in_another_encoding_says_what_to_do(tmp_path, capsys):
    path = write(tmp_path, "Sj\u00f6gren.ti.\n".encode("cp1252"))
    assert cli.main(["translate", "--strategy", path]) == 2
    assert "save it as UTF-8" in capsys.readouterr().err


def test_saving_records_names_what_the_search_leaves_out(tmp_path, capsys, monkeypatch):
    monkeypatch.setattr(cli.export, "export", lambda client, lines, form: ("1\n", 1))
    path = write(tmp_path, "\n".join(EXCLUDED).encode())
    out = str(tmp_path / "ids.txt")
    assert cli.main(["export", "--strategy", path, "--out", out, "--format", "pmids"]) == 0
    assert "nothing is excluded" in capsys.readouterr().err
