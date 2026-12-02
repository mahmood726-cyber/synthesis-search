"""Tests for the faults the third review found (docs/review-2026-12-01.md)."""
import base64
import datetime as dt
import json
import re
import threading
import time
import urllib.error
import urllib.request

import pytest
from test_ictrp import export, trial
from test_receipt import multipart, post
from test_registry import A, TEXT, reg, study, transport, xray_fake

from allsearch import eutils, forms, ictrp, ictrp_view, merge, receipt, web


def trials(*records):
    return ictrp.parse(export(*records))["trials"]


def groups(*records):
    return [[r["id"] for r in g] for g, _ in ictrp.joined(trials(*records))]


# ---- finding 1: joining ------------------------------------------------------

def test_a_master_protocol_listed_by_two_studies_does_not_make_them_one_trial():
    got = groups(
        trial("NCT00000001", "ClinicalTrials.gov", Secondary_ID="NCT00000099"),
        trial("NCT00000002", "ClinicalTrials.gov", Secondary_ID="NCT00000099"),
        trial("NCT00000099", "ClinicalTrials.gov"))
    assert len(got) == 3


def test_a_trial_is_not_joined_to_another_number_of_its_own_register():
    parsed = trials(trial("NCT00000001", "ClinicalTrials.gov", Secondary_ID="NCT00000002"),
                    trial("NCT00000002", "ClinicalTrials.gov"))
    assert len(ictrp.joined(parsed)) == 2
    assert parsed[0]["related"] == ["NCT00000002"] and parsed[1]["related"] == ["NCT00000001"]


def test_a_cross_register_number_still_joins():
    assert groups(trial("NCT00000001", "ClinicalTrials.gov"),
                  trial("ChiCTR2000000001", "ChiCTR", Secondary_ID="NCT00000001")) == [
        ["NCT00000001", "ChiCTR2000000001"]]


@pytest.mark.parametrize("words", [
    "Extension of NCT00000001", "Protocol 2019-123456-78", "SPONSOR/2012-001234-12/A",
    "Rollover from NCT00000001; see ISRCTN12345678"])
def test_a_number_inside_other_words_is_not_a_number(words):
    got = groups(trial("NCT00000001", "ClinicalTrials.gov"),
                 trial("ChiCTR2000000001", "ChiCTR", Secondary_ID=words))
    assert len(got) == 2


@pytest.mark.parametrize("a, b", [("CTIS2024-513719-28-00", "CTIS2024-513719-28-01")])
def test_two_ctis_numbers_with_different_endings_are_two_numbers(a, b):
    assert ictrp.key(a) == ictrp.key(b)
    assert not ictrp.same_number(ictrp.parts(a), ictrp.parts(b))
    assert len(groups(trial(a, "CTIS"), trial(b, "CTIS"))) == 2


def test_a_ctis_number_without_its_ending_still_matches_one_with():
    assert ictrp.same_number(ictrp.parts("EU CT 2024-513719-28"),
                             ictrp.parts("CTIS2024-513719-28-00"))


@pytest.mark.parametrize("text", [
    "NCT 00000001", "nct00000001", "NCT00000001 (ClinicalTrials.gov)",
    "NCT00000001 [Registered on: 12/05/2020]"])
def test_spaced_or_annotated_numbers_are_read(text):
    assert ictrp.key(text) == "NCT00000001"


def test_ctri_numbers_are_compared_with_their_zeros():
    assert ictrp.key("CTRI/2023/12/60807") == ictrp.key("CTRI/2023/12/060807")


# ---- finding 2: every record is listed ---------------------------------------

def merged_html(*records):
    group = ictrp.joined(ictrp.parse(export(*records))["trials"])[0][0]
    return merge._numbers([dict(r, source=merge.WHO) for r in group])


def test_country_copies_are_each_listed_with_their_own_status():
    html = merged_html(
        trial("EUCTR2012-001234-12-DE", "EU Clinical Trials Register", Recruitment_Status="Completed"),
        trial("EUCTR2012-001234-12-GB", "EU Clinical Trials Register", Recruitment_Status="Withdrawn"))
    assert "EUCTR2012-001234-12-DE" in html and "EUCTR2012-001234-12-GB" in html
    assert "<b class='bad'>Withdrawn</b>" in html and "statuses differ" in html


def test_a_number_held_by_both_sources_is_one_line_with_both_tags():
    group = [dict(trial_, source=src) for trial_, src in
             zip(trials(trial(A, "ClinicalTrials.gov"), trial(A, "ClinicalTrials.gov")),
                 (merge.CTGOV, merge.WHO))]
    assert merge._numbers(group).count(A) == 1


# ---- finding 3: WHO's processing date and name --------------------------------

def test_the_merged_list_names_who_ictrp_and_shows_when_who_processed_each_record():
    html = merged_html(trial("ChiCTR2000000001", "ChiCTR", Last_Refreshed_on="12 January 2026"))
    assert "WHO ICTRP export" in html and "processed by WHO ICTRP 12 January 2026" in html


def test_the_receipt_keeps_the_register_status_and_processed_date():
    built = merge.build(Client(), "S", [], trials(trial(Last_Refreshed_on="12 January 2026")))
    [entry] = receipt._listing(built["trials"])
    assert entry["numbers"][0]["processed"] == "12 January 2026"
    assert entry["numbers"][0]["register"] == "ChiCTR"


class Client:
    def search(self, term, retmax=0):
        return 0, []

    def matching(self, query, pmids):
        return set()

    def describe(self, ids):
        return {}


# ---- finding 4: contact details ----------------------------------------------

def test_a_dropped_file_is_held_as_what_was_read_not_as_the_file(tmp_path):
    srv = web.Server(0, client=lambda: Client(), downloads=tmp_path)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        data = export(trial())
        post(f"http://127.0.0.1:{srv.server_address[1]}/who", *multipart({}, ("a.xml", data)))
        [(name, held)] = srv.uploads.values()
        assert isinstance(held, dict) and "person@example.org" not in repr(held)
        assert not any(isinstance(v, bytes) for v in held.values())
    finally:
        srv.shutdown()
        srv.server_close()


# ---- finding 5: wording ------------------------------------------------------

def merged_section(**more):
    return merge.section(Client(), "S", "f.xml", ictrp.parse(export(trial())), None, None, **more)


def test_the_heading_and_groups_do_not_claim_a_systematic_search_or_a_missed_paper():
    html = merged_section()
    assert "not a systematic search of all registers" in html
    assert "all registry sources" not in html
    assert "Papers linked to these trials that your PubMed search did not return" in html
    assert "1 record became 1 trial." in html


def test_none_found_says_which_field_is_meant():
    assert "no PubMed record carries this number" in merged_section()


def test_a_number_that_cannot_be_searched_is_named():
    html = merge.section(Client(), "S", "f.xml", ictrp.parse(export(trial("ABC 1", "X"))),
                         None, None)
    assert "cannot be searched" in html and "ABC 1" in html


def test_the_who_page_counts_distinct_trials_and_flags_missing_partners():
    data = export(trial("NCT00000001", "ClinicalTrials.gov"),
                  trial("ChiCTR2000000001", "ChiCTR", Secondary_ID="NCT00000001"),
                  trial("ISRCTN00000003", "ISRCTN", other_records="Yes"))
    parsed = ictrp.parse(data)
    assert parsed["distinct"] == 2 and parsed["linked_missing"] == 1
    html = ictrp_view.results(parsed, "f.xml")
    assert "3 records from f.xml: 2 distinct trials" in html
    assert "another registration exists; not in this file" in html


# ---- finding 8: dates --------------------------------------------------------

def test_a_future_export_date_is_warned_about():
    html = ictrp_view.stale({"exported": (dt.date.today() + dt.timedelta(days=9))
                             .strftime("%m/%d/%Y 00:00:00")})
    assert "in the future" in html
    assert ictrp_view.stale({"exported": dt.date.today().strftime("%m/%d/%Y 09:00:00")}) == ""


# ---- parsing: refusals that were wrong, and one that was missing -------------

def test_one_bad_record_is_skipped_and_counted_not_fatal():
    got = ictrp.parse(export(trial(), trial(TrialID="")))
    assert len(got["trials"]) == 1 and got["skipped"] == 1
    assert "left out" in ictrp_view.file_notes(got)


def test_a_control_character_is_removed_and_counted():
    data = export(trial(Public_title="a\x0bb")).replace(b"\\x0b", b"")
    got = ictrp.parse(data)
    assert got["cleaned"] == 1 and got["trials"][0]["title"] == "ab"


def test_the_text_entity_inside_a_title_is_not_a_document_type():
    data = export(trial(Public_title="a <!ENTITY b")).replace(b"&lt;", b"<!")  # raw text
    got = ictrp.parse(export(trial(Public_title="see <!DOCTYPE and <!ENTITY words")))
    assert "DOCTYPE" in got["trials"][0]["title"]
    with pytest.raises(ictrp.IctrpError):
        ictrp.parse(data.replace(b"<!<!ENTITY b", b"<!DOCTYPE x [<!ENTITY a 'b'>]>"))


def test_a_csv_is_told_to_use_the_xml_export():
    with pytest.raises(ictrp.IctrpError, match="CSV"):
        ictrp.parse(b"TrialID,Source_Register\r\nA,B\r\n")


def test_a_blank_export_date_on_one_record_does_not_hide_the_date():
    got = ictrp.parse(export(trial(), trial("ISRCTN00000002", "ISRCTN", Export_date="")))
    assert got["exported"] == "12/01/2026 18:51:19"


def test_posted_results_are_seen_without_a_link():
    got = ictrp.parse(export(trial(results_date_posted="01/01/2026")))
    assert got["trials"][0]["has_results"] is True


# ---- the receipt -------------------------------------------------------------

def test_the_receipt_says_first_that_it_is_not_proof_and_what_was_not_searched():
    html = receipt.card(receipt.build())
    assert html.index("not a signature, not proof") < html.index("Download the receipt")
    assert "not_searched" in receipt.encode(receipt.build())[0].decode()


def test_a_failed_registry_search_is_in_the_receipt():
    made = receipt.build(asked=True, ctgov_error="the registry refused")
    assert made["clinicaltrials_gov"] == {"failed": "the registry refused"}


def test_a_large_receipt_is_trimmed_and_says_so(monkeypatch):
    monkeypatch.setattr(receipt, "MAX_BYTES", 50)
    html = receipt.card({"schema": "x", "created_utc": "2026-12-01 00:00:00",
                         "trials": [{"numbers": "y" * 200}]})
    assert "too large for the receipt file" in html


# ---- uploads and the page's limits -------------------------------------------

def test_a_form_of_many_tiny_parts_is_refused_before_parsing_them():
    body = b"".join(f'--B\r\nContent-Disposition: form-data; name="f{n}"\r\n\r\nx\r\n'.encode()
                    for n in range(forms.MAX_PARTS + 50)) + b"--B--\r\n"
    started = time.time()
    with pytest.raises(forms.FormError):
        forms.parse("multipart/form-data; boundary=B", body)
    assert time.time() - started < 1


def test_a_quoted_boundary_and_escaped_quotes_are_read():
    body = (b'--b1\r\nContent-Disposition: form-data; name="a\\"b"\r\n\r\nv\r\n'
            b'--b1\r\nContent-Disposition: form-data; name="upload"; filename="x\\"y.xml"\r\n'
            b"\r\n<a/>\r\n--b1--\r\n")
    fields, files = forms.parse('multipart/form-data; boundary="b1"', body)
    assert fields == {'a"b': ["v"]} and files == {"upload": [('x"y.xml', b"<a/>")]}


@pytest.fixture
def server(tmp_path):
    srv = web.Server(0, client=lambda: eutils.PubMed(transport=xray_fake, sleep=lambda _: None),
                     registry_client=lambda: reg(transport([study(A)])), downloads=tmp_path)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield srv, f"http://127.0.0.1:{srv.server_address[1]}", tmp_path
    srv.shutdown()
    srv.server_close()


def test_an_invalid_dropped_file_is_refused_and_not_held(server):
    srv, url, _ = server
    status, html = post(url + "/who", *multipart({}, ("junk.xml", b"<html/>")))
    assert "not an XML export" in html and not srv.uploads


def test_a_dropped_file_and_a_chosen_one_are_combined(server):
    srv, url, folder = server
    (folder / "ICTRP-Results.xml").write_bytes(export(trial()))
    body, kind = multipart({"strategy": TEXT, "known": "", "who": "ICTRP-Results.xml"},
                           ("drop.xml", export(trial("ISRCTN00000002", "ISRCTN"))))
    _, html = post(url + "/run", body, kind)
    assert "WHO files: ICTRP-Results.xml, drop.xml" in html


def test_the_text_of_a_form_stays_small_even_when_it_is_multipart(server, monkeypatch):
    _, url, _ = server
    monkeypatch.setattr(web, "MAX_BODY", 1000)
    body, kind = multipart({"strategy": "x" * 5000})
    assert post(url + "/translate", body, kind)[0] == 413


def test_one_very_long_strategy_line_is_refused(server):
    _, url, _ = server
    body, kind = multipart({"strategy": "a" * (web.MAX_LINE_CHARS + 1) + ".ti."})
    status, html = post(url + "/translate", body, kind)
    assert "at most 20,000 characters" in html


def test_an_oversize_upload_gets_a_reply_the_browser_can_read(server, monkeypatch):
    _, url, _ = server
    monkeypatch.setattr(web, "MAX_UPLOAD", 2000)
    status, html = post(url + "/who", *multipart({}, ("big.xml", b"x" * 20000)))
    assert status == 413 and "up to" in html


def test_the_chooser_names_the_folder_the_pattern_and_the_save_time(server):
    _, url, folder = server
    (folder / "ICTRP-Results.xml").write_bytes(export(trial()))
    html = urllib.request.urlopen(url + "/who", timeout=10).read().decode()
    assert "ICTRP-Results*.xml" in html and "saved 20" in html
    assert "XML</b> export, not CSV" in html


def test_reading_held_uploads_while_another_is_added_does_not_crash(server):
    srv, url, _ = server
    stop = threading.Event()
    errors = []

    def writer():
        n = 0
        while not stop.is_set():
            n += 1
            parsed = ictrp.parse(export(trial(f"ISRCTN{n:08d}", "ISRCTN")))
            srv.hold(parsed["sha256"], f"f{n}.xml", parsed)
            time.sleep(0.001)

    thread = threading.Thread(target=writer)
    thread.start()
    try:
        for _ in range(60):
            try:
                urllib.request.urlopen(url + "/who", timeout=10).read()
            except (urllib.error.URLError, OSError) as error:
                errors.append(error)
    finally:
        stop.set()
        thread.join()
    assert not errors


# ---- finding 6: the word rules ----------------------------------------------

from allsearch import ovid, refine  # noqa: E402


def word_verdict(line, title="", ab="", kw=()):
    record = {"ti": [title], "ab": [ab], "ot": [""], "kw": list(kw), "mh": [], "nm": []}
    return refine.matches(ovid.parse([line]), record)


@pytest.mark.parametrize("line, title", [
    ("crohn's.ti.", "Crohns disease in adults"), ("crohn's.ti.", "Crohn's disease"),
    ("(u.s.).ti.", "US adults"), ("covid-19.ti.", "COVID19 in children"),
    ("covid-19.ti.", "COVID-19 in children"), ("beta-blocker*.ti.", "betablockers in AF")])
def test_a_record_spelled_differently_from_the_query_is_kept(line, title):
    assert word_verdict(line, title) is True


@pytest.mark.parametrize("line", ["asthma.tw.", "asthma.kf.", "asthma.ot.", "asthma.kw."])
def test_a_field_of_uncertain_scope_never_removes_a_record(line):
    assert word_verdict(line, "something else") is None
    assert word_verdict(line, "asthma in adults") in (True, None)


def test_title_and_abstract_still_remove_and_mp_removes_only_words_without_digits():
    assert word_verdict("asthma.ti.", "other") is False
    assert word_verdict("asthma.ab.", "other", ab="nothing") is False
    assert word_verdict("asthma.mp.", "other") is False
    assert word_verdict("50-78-2.mp.", "other") is None  # a registry number: not judged


def test_a_truncation_limit_is_not_a_registry_number():
    assert word_verdict("exercis*1.mp.", "other") is False   # mp without a real digit may remove
    assert word_verdict("covid19.mp.", "other") is None      # a digit: not judged


@pytest.mark.parametrize("line, title, expected", [
    ("(blood adj3 clot*).ti.", "clots in the blood", True),
    ("(blood adj3 clot*).ti.", "clots found in the blood", False),
    ("thromb$4.ti.", "thrombosis", True), ("thromb$3.ti.", "thrombosis", False),
    ("wom?n.ti.", "women", True), ("wom?n.ti.", "womn", True), ("wom#n.ti.", "womn", False),
    ("heart failure.ti.", "chronic heart failure", True),
    ("heart failure.ti.", "failure of the heart", False)])
def test_indexed_word_matching_gives_the_same_answers(line, title, expected):
    assert word_verdict(line, title) is expected


def test_where_a_pattern_matches_is_found_once_per_field():
    words = refine.Words("a b a c a".split())
    assert list(words.positions("a")) == [0, 2, 4] and list(words.positions("z")) == []
    wild = refine._word_pattern("a*")
    assert list(words.positions(wild)) == [0, 2, 4]
    assert words.positions(wild) is words.positions(wild)


def test_the_cache_of_measured_records_is_keyed_by_date_and_lost_originals():
    import pathlib
    text = pathlib.Path(__file__).resolve().parents[1].joinpath(
        "scripts", "refine_measure.py").read_text("utf-8")
    assert 'saved["cutoff"]' in text and 'saved["lost"]' in text and "cache.get(\"key\")" in text


def test_each_sources_date_is_credited_to_that_source_only():
    ct = dict(trials(trial(A, "ClinicalTrials.gov"))[0], source=merge.CTGOV, processed="2026-12-01T10:00:04")
    who = dict(trials(trial(A, "ClinicalTrials.gov", Last_Refreshed_on="31 August 2026"))[0],
               source=merge.WHO)
    html = merge._numbers([ct, who])
    assert "processed by WHO ICTRP 31 August 2026" in html
    assert "data of 2026-12-01T10:00:04" in html
    assert "processed by WHO ICTRP 2026-12-01" not in html


def test_statuses_that_differ_only_in_capitals_are_not_a_conflict():
    ct = dict(trials(trial(A, "ClinicalTrials.gov"))[0], source=merge.CTGOV, status="recruiting")
    who = dict(trials(trial(A, "ClinicalTrials.gov", Recruitment_Status="Recruiting"))[0],
               source=merge.WHO)
    assert "statuses differ" not in merge._numbers([ct, who])
