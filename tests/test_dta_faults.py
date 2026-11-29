"""Faults the second held-out test exposed, fixed afterwards (development)."""
import pytest

from allsearch import lint, ovid, pubmed


def query(*lines):
    return pubmed.translate(list(lines))


def effects(notes):
    return {n.effect for n in notes}


def test_remove_duplicates_keeps_the_line_and_searches_no_command_words():
    raw = ["asthma.tw.", "wheez*.tw.", "1 and 2", "remove duplicates from 3"]
    translated, _ = query(*raw)
    assert translated == query(*raw[:3])[0]
    assert "duplicates" not in translated
    assert any("duplicates" in f["message"] for f in lint.lint(raw))


def test_remove_duplicates_of_a_later_line_is_refused():
    assert ovid.parse(["asthma.tw.", "remove duplicates from 5"])[1].error


@pytest.mark.parametrize("command", [
    "remove retracted from 1", "dedup 1", "from 1 keep 1-5", "sort 1 by yr", "use ppez",
    "limit 1-2 to humans", "..dedup 1"])
def test_other_commands_are_refused_not_searched(command):
    lines = ovid.parse(["asthma.tw.", "wheeze.tw.", command])
    assert lines[2].error


@pytest.mark.parametrize("words", [
    "limit of detection.tw.", "use of antibiotics.tw.", "rank sum.tw.", "sort.tw."])
def test_words_that_look_like_commands_are_still_searched_when_labelled(words):
    assert not ovid.parse([words])[0].error


@pytest.mark.parametrize("code", ["ra", "ri", "us"])
def test_retired_imaging_subheadings_become_diagnostic_imaging(code):
    translated, notes = query(f"Lung/{code}")
    assert translated == '"Lung/diagnostic imaging"[mh:noexp]'
    assert "may add records" in effects(notes)
    translated, notes = query(f"{code}.fs.")
    assert translated == '"diagnostic imaging"[sh]' and "may add records" in effects(notes)


def test_an_excluded_retired_subheading_is_not_widened():
    for excluded in ("Lung/us", "us.fs."):
        translated, notes = query("asthma.ti.", excluded, "1 not 2")
        assert translated == "asthma[ti]" and "exclusion narrowed" in effects(notes)


def test_diagnostic_use_on_a_heading_searches_the_heading_alone():
    translated, notes = query("exp Lasers/du, di")
    assert translated == '"Lasers"[mh]' and "may add records" in effects(notes)
    translated, notes = query("asthma.ti.", "Lasers/du", "1 not 2")
    assert translated == "asthma[ti]" and "exclusion narrowed" in effects(notes)


def test_floating_diagnostic_use_is_still_refused():
    with pytest.raises(pubmed.Untranslatable):
        query("(di or du).fs.")


def test_registry_number_field_searches_number_substance_and_heading():
    translated, notes = query('"K39 antigen, Leishmania".rn.')
    assert translated == ('("K39 antigen, Leishmania"[rn] OR "K39 antigen, Leishmania"[nm]'
                          ' OR "K39 antigen, Leishmania"[mh:noexp])')
    assert "may differ" in effects(notes)


@pytest.mark.parametrize("line", ['insul*.rn.', "insulin.rn,tw."])
def test_registry_number_field_refuses_what_it_cannot_do(line):
    with pytest.raises(pubmed.Untranslatable):
        query(line)


def test_an_excluded_registry_term_is_left_out():
    translated, _ = query("asthma.ti.", "insulin.rn.", "1 not 2")
    assert translated == "asthma[ti]"


@pytest.mark.parametrize("label", [".tw,ot.", ".ti,ab,hw.", ".hw.", ".ot."])
def test_original_title_and_heading_word_widen_to_all_fields(label):
    translated, notes = query(f"lesion{label}")
    assert translated == "lesion[all]" and "may differ" in effects(notes)
    translated, _ = query("asthma.ti.", f"lesion{label}", "1 not 2")
    assert translated == "asthma[ti]"


def test_a_field_list_written_with_spaces_stays_refused():
    assert ovid.parse(["(tuberculosis or tuberculous).ti. ab ."])[0].error


@pytest.mark.parametrize("code,name", [("se", "metabolism"),
                                       ("ut", "statistics and numerical data")])
def test_other_retired_subheadings_follow_pubmeds_own_renaming(code, name):
    translated, notes = query(f"Insulin/{code}")
    assert translated == f'"Insulin/{name}"[mh:noexp]' and "may add records" in effects(notes)


@pytest.mark.parametrize("code", ["aa", "bi", "bs", "ch", "cs", "is", "sc", "ul"])
def test_current_subheadings_that_were_missing_are_read_without_a_note(code):
    translated, notes = query(f"Insulin/{code}")
    assert translated == f'"Insulin/{pubmed.SUBHEADINGS[code]}"[mh:noexp]' and not notes


def test_a_subheading_with_no_current_name_stays_refused():
    with pytest.raises(pubmed.Untranslatable):
        query("Hospitals/ma")
