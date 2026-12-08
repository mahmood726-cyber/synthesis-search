"""Silent faults found by the review of 2026-11-29. Each searched wrongly without refusing."""
import http.client
import json
import sys
from pathlib import Path

import pytest

from allsearch import eutils, europepmc, inputs, ovid, pubmed, registry, report, web, xray

ROOT = Path(__file__).resolve().parents[1]
STRATEGY = ["exp Asthma/", "wheez*.tw.", "1 or 2"]


def read(text):
    return inputs.strategy_lines(text)


def translate(*lines):
    return pubmed.translate(list(lines))


def effects(notes):
    return {n.effect for n in notes}


# ---- typed line numbers -------------------------------------------------

@pytest.mark.parametrize("form", [
    "{n} {line}", "{n}. {line}", "{n}) {line}", "{n}\t{line}", "{n}: {line}", "#{n} {line}",
    "  {n}  {line}", "{n}.{line}"])
def test_numbered_strategies_lose_their_numbers_in_every_style(form):
    text = "\n".join(form.format(n=n, line=line) for n, line in enumerate(STRATEGY, 1))
    assert read(text) == STRATEGY


def test_blank_lines_do_not_count():
    assert read("1 exp Asthma/\n\n2 wheez*.tw.\n\n3 1 or 2\n") == STRATEGY


# Refused until 8 December 2026. A title is now left out, and said to be, when the lines
# under it are numbered 1, 2, 3, so no line reference can shift.
@pytest.mark.parametrize("mark", [".", ""])
def test_a_title_above_confirmed_numbers_is_left_out(mark):
    lines = [f"{n}{mark} {line}" for n, line in enumerate(STRATEGY, 1)]
    assert read("\n".join(["Ovid MEDLINE ALL", *lines])) == STRATEGY


@pytest.mark.parametrize("text", [
    "1. a1.ti.\n2. copd.ti.\n4. child.ti.\n5. adult.ti.\n6. 2 and 4",   # a gap
    "1. child.ti.\n2. asthma.ti. or severe\nwheeze.ti.\n3. 1 and 2",     # a wrapped line
    "1 child.ti.\n2 asthma.ti. or severe\nwheeze.ti.\n3 1 and 2",
    "2. asthma.ti.\n3. wheeze.ti.",                                      # starts at 2
    "1 exp Asthma/\n2 wheez*.tw.\n1 or 2",                               # last unnumbered
])
def test_numbers_that_cannot_be_confirmed_are_refused(text):
    with pytest.raises(ValueError, match="number"):
        read(text)


@pytest.mark.parametrize("lines", [
    ["2020.yr."], ["2.5 mg.tw."], ["5 mg.tw."], ["asthma.tw.", "2020.yr.", "1 and 2"],
    ["asthma.tw.", "5 fluorouracil.tw.", "1 and 2"],
    ["asthma.tw.", "wheeze.tw.", "1 not 2"], ["a1.ti.", "b1.ti.", "1 or 2", "3 and 2"],
    ["asthma.tw.", "wheeze.tw.", "or/1-2"]])
def test_text_that_starts_with_digits_is_left_alone(lines):
    assert read("\n".join(lines)) == lines


def outcome(lines):
    try:
        return pubmed.translate(lines)[0]
    except pubmed.Untranslatable:
        return "refused"


def test_every_benchmark_strategy_survives_reading_numbered_or_not():
    checked = 0
    for path in sorted((ROOT / "data" / "benchmark").glob("clef2019-*.json")):
        for topic in json.loads(path.read_text(encoding="utf-8"))["topics"]:
            original = [line.strip() for line in topic["query_lines"]]
            lines = [ovid.normalise(line).strip() for line in original]
            assert read("\n".join(original)) == lines, topic["id"]
            assert outcome(lines) == outcome(original), topic["id"]
            for form in ("{} {}", "{}. {}"):
                numbered = "\n".join(form.format(n, line) for n, line in enumerate(lines, 1))
                assert read(numbered) == lines, (topic["id"], form)
            checked += 1
    assert checked >= 60


@pytest.mark.parametrize("title", [
    "Ovid MEDLINE ALL", "Ovid MEDLINE(R) 1946 to Present", "MEDLINE (Ovid) search strategy",
    "Database: Ovid MEDLINE", "Search strategy", "MEDLINE ALL <1946 to November 2026>"])
def test_a_pasted_title_is_refused_even_without_line_numbers(title):
    with pytest.raises(pubmed.Untranslatable, match="heading"):
        translate(title, "asthma.ti.", "child.ti.", "1 and 2")


@pytest.mark.parametrize("line", ["medline.tw.", "ovid*.ti.", "search strategy.ti,ab.", "medline"])
def test_those_words_are_still_searchable(line):
    assert not ovid.parse([line])[0].error


def test_a_question_is_not_a_search_line():
    line = ovid.parse(["Does aspirin prevent stroke in older adults?"])[0]
    assert "question" in line.error


# ---- syntax that was sent as text --------------------------------------

@pytest.mark.parametrize("line", [
    "ther$.fs.", "dt,th.fs.", "asthm$.sh.", "ran?omi?ed.pt.", "ran*mized.pt.", "tri$.pt."])
def test_wildcards_and_code_lists_in_exact_fields_are_refused(line):
    with pytest.raises(pubmed.Untranslatable):
        translate(line)


def test_a_truncated_publication_type_is_truncated_not_sent_as_a_symbol():
    assert translate("randomi$.pt.")[0] == '"randomi*"[pt:noexp]'
    assert translate('"case report*".pt.')[0] == '"case report*"[pt:noexp]'


def test_a_wildcard_before_a_word_is_ignored_and_said():
    query, notes = translate("$occlus*.ti.")
    assert query == "occlus*[ti]" and "may differ" in effects(notes)


def test_a_publication_type_may_contain_a_comma():
    assert translate('"clinical trial, phase iii".pt.')[0] == '"clinical trial, phase iii"[pt:noexp]'


@pytest.mark.parametrize("line", [
    "asthma.tw.and child.tw.", "asthma.tw.,", "asthma.tw..", "asthma.ti,ab,kf,floc."])
def test_damaged_labels_are_refused(line):
    with pytest.raises(pubmed.Untranslatable):
        translate(line)


@pytest.mark.parametrize("words", ["e.g.", "i.v.", "St.John"])
def test_ordinary_dots_are_still_words(words):
    assert not ovid.parse([f"{words}.tw."])[0].error


def test_a_typeset_asterisk_is_truncation():
    assert translate("random∗.ti.")[0] == "random*[ti]"


def test_or_written_against_a_slash_is_the_operator():
    assert translate("exp Sternum/or exp Thorax/")[0] == \
        translate("exp Sternum/ or exp Thorax/")[0]
    assert translate("Sternum/or sternotomy.tw.")[0] == \
        translate("Sternum/ or sternotomy.tw.")[0]
    assert '"Sternum/analysis"' in translate("Sternum/an")[0]


def test_curly_quotes_are_quotes():
    assert translate("“heart failure”.ti.")[0] == translate('"heart failure".ti.')[0]


@pytest.mark.parametrize("line", ["anti*inflammator*.ti,ab.", "an$emi$.ti."])
def test_a_wildcard_inside_a_truncated_word_is_not_passed_on(line):
    with pytest.raises(pubmed.Untranslatable):
        translate(line)


# ---- adjacency ----------------------------------------------------------

def test_chained_adjacency_allows_every_gap():
    query, _ = translate("(heart adj3 failure adj3 elderly).ti,ab.")
    assert query == '"heart failure elderly"[tiab:~4]'


def test_adj0_is_refused():
    with pytest.raises(pubmed.Untranslatable):
        translate("(heart adj0 failure).ti.")


@pytest.mark.parametrize("label", ["ab,sh", "ab,pt"])
def test_adjacency_does_not_drop_a_field_it_cannot_search(label):
    with pytest.raises(pubmed.Untranslatable):
        translate(f"(heart adj3 failure).{label}.")


def test_adjacency_keeps_keyword_fields():
    query, _ = translate("(heart adj3 failure).ti,ab,kf.")
    assert '"heart failure"[tiab:~2]' in query and "(heart[ot] AND failure[ot])" in query


def test_adjacency_with_heading_words_widens_instead_of_dropping_them():
    query, notes = translate("(heart adj3 failure).ti,ab,hw.")
    assert query == "(heart[all] AND failure[all])" and "may add records" in effects(notes)


# ---- exclusions must not grow ------------------------------------------

def test_an_excluded_subheading_or_publication_type_is_not_exploded():
    assert translate("asthma.ti.", "th.fs.", "1 not 2")[0] == \
        '(asthma[ti] NOT "therapy"[sh:noexp])'
    assert translate("asthma.ti.", "clinical trial.pt.", "1 not 2")[0] == \
        '(asthma[ti] NOT "clinical trial"[pt:noexp])'
    query, notes = translate("asthma.ti.", "exp Neoplasms/th", "1 not 2")
    assert query == '(asthma[ti] NOT "Neoplasms/therapy"[mh:noexp])'
    assert "exclusion narrowed" in effects(notes)


def test_wanted_subheadings_say_they_may_add_and_publication_types_are_exact():
    assert "may add records" in effects(translate("th.fs.")[1])
    query, notes = translate("clinical trial.pt.")
    assert query == '"clinical trial"[pt:noexp]' and "may add records" not in effects(notes)


def test_a_dropped_limited_truncation_is_noted():
    query, notes = translate("asthma.ti.", "child$3.ti.", "1 not 2")
    assert query == "asthma[ti]" and "exclusion narrowed" in effects(notes)


# ---- network ------------------------------------------------------------

def client(transport):
    return eutils.PubMed(transport=transport, sleep=lambda _: None)


@pytest.mark.parametrize("reply", [
    b"<eFetchResult><ERROR>Unable to obtain</ERROR></eFetchResult>",
    b"<PubmedArticleSet><ERROR>x</ERROR></PubmedArticleSet>", b"<html></html>"])
def test_an_error_reply_to_a_record_lookup_is_not_an_empty_result(reply):
    with pytest.raises(eutils.PubMedError):
        client(lambda *_: reply).describe(["1"])


def test_a_temporary_search_failure_inside_the_reply_is_retried():
    replies = [{"ERROR": "Search Backend failed: HTTP request returned 502 status."},
               {"count": "1", "idlist": ["7"]}]

    def transport(*_):
        return json.dumps({"esearchresult": replies.pop(0)}).encode()
    assert client(transport).search("x", retmax=1) == (1, ["7"])


def test_other_search_errors_are_not_retried():
    calls = []

    def transport(*_):
        calls.append(1)
        return json.dumps({"esearchresult": {"ERROR": "Invalid query"}}).encode()
    with pytest.raises(eutils.PubMedError):
        client(transport).search("x")
    assert len(calls) == 1


def cut(*_):
    raise http.client.IncompleteRead(b"half")


@pytest.mark.parametrize("call,error", [
    (lambda: client(cut).search("x"), eutils.PubMedError),
    (lambda: europepmc.EuropePMC(transport=cut, sleep=lambda _: None).search("x"),
     europepmc.EuropePMCError),
    (lambda: registry.Registry(transport=cut, sleep=lambda _: None).search("x"),
     registry.RegistryError)])
def test_a_cut_off_reply_is_reported_by_each_client(call, error):
    with pytest.raises(error):
        call()


def test_a_registry_that_repeats_a_page_does_not_loop():
    study = {"protocolSection": {"identificationModule": {"nctId": "NCT00000001"}},
             "hasResults": False}
    calls = []

    def transport(url):
        calls.append(url)
        assert len(calls) < 20, "looping"
        if url.endswith("version"):
            return b'{"dataTimestamp": "t"}'
        return json.dumps({"totalCount": 2, "studies": [study],
                           "nextPageToken": "same"}).encode()
    with pytest.raises(registry.RegistryError, match="repeated"):
        registry.Registry(transport=transport, sleep=lambda _: None).search("x")


# ---- what the pages say -------------------------------------------------

def test_unused_lines_stop_the_page_saying_all_is_well():
    html = web.translation_view(["asthma.ti.", "child.ti.", "steroid*.ti.", "1 and 2"])
    assert "Only part of this strategy" in html and "can be searched</p>" not in html
    assert "can be searched</p>" in web.translation_view(["asthma.ti."])


def test_with_no_known_studies_the_report_says_misses_were_not_tested():
    from test_xray import STRATEGY as strategy, client as fake
    html = report.render(xray.xray(strategy, [], fake(), title="t"))
    assert "not tested" in html and "No known study in PubMed was missed" not in html


# ---- the code that ran is recorded --------------------------------------

def test_a_saved_measurement_names_the_code_that_made_it(tmp_path):
    sys.path.insert(0, str(ROOT / "scripts"))
    import fidelity
    out = tmp_path / "r.json"
    fidelity.run({"commit": "c", "split": "s", "topics": []}, {}, client(cut), out)
    saved = json.loads(out.read_text(encoding="utf-8"))
    assert saved["run"]["code_commit"] and saved["run"]["at"].endswith("UTC")
    assert saved["run"]["requests"] == 0 and saved["run"]["warnings"] == []
