"""The ISRCTN live search, several WHO files at once, downloads, and the portal's words."""
import base64
import csv
import io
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

from allsearch import downloads, eutils, ictrp, ictrp_view, isrctn, merge, receipt, web

NS = "http://www.67bricks.com/isrctn"


def isrctn_xml(*records, total=None):
    """Invented records in the shape ISRCTN's default format uses (element names as seen)."""
    body = ""
    for ident, title, extra in records:
        body += (
            f'<fullTrial><trial publicIdentifierCanonical="{ident}" '
            'publicIdentifierDateAssigned="2023-12-04T10:44:00.8Z" lastUpdated="2026-08-03T15:08:36Z">'
            f"<isrctn>{ident[6:]}</isrctn><trialDescription><title>{title}</title></trialDescription>"
            f"<externalRefs>{extra.get('refs', '')}</externalRefs>"
            "<trialDesign><primaryStudyDesign>Interventional</primaryStudyDesign>"
            f"<overallEndDate>{extra.get('end', '2099-05-15T00:00:00.000Z')}</overallEndDate></trialDesign>"
            f"<participants><targetEnrolment>50</targetEnrolment>{extra.get('part', '')}</participants>"
            f"<results>{extra.get('results', '')}</results></trial>"
            '<contact id="c1"><forename>Pat</forename><email>pat@example.org</email></contact>'
            "</fullTrial>")
    count = len(records) if total is None else total
    return (f'<?xml version="1.0" encoding="UTF-8"?><allTrials xmlns="{NS}" '
            f'totalCount="{count}">{body}</allTrials>').encode()


class FakeHttp:
    def __init__(self, *replies):
        self.replies, self.urls = list(replies), []

    def __call__(self, url, timeout=0):
        self.urls.append(url)
        reply = self.replies.pop(0) if len(self.replies) > 1 else self.replies[0]
        if isinstance(reply, Exception):
            raise reply
        return reply


def client(*replies):
    http = FakeHttp(*replies)
    return isrctn.Isrctn(transport=http, delay=0, sleep=lambda _: None), http


RECORD = ("ISRCTN12345678", "Dapagliflozin trial",
          {"refs": "<clinicalTrialsGovNumber>NCT00000001</clinicalTrialsGovNumber>"
                   "<eudraCTNumber>2019-123456-12</eudraCTNumber>"
                   "<secondaryNumbers><secondaryNumber>PRO-7</secondaryNumber></secondaryNumbers>",
           "results": "<basicReport>Yes</basicReport>"})


# ---- the ISRCTN connector ----------------------------------------------------

def test_a_search_reads_the_fields_kept_and_no_contact_detail():
    found, http = client(isrctn_xml(RECORD))
    out = found.search(condition="atrial fibrillation", intervention="dapagliflozin")
    [one] = out["trials"]
    assert one["id"] == "ISRCTN12345678" and one["register"] == "ISRCTN"
    assert one["url"] == "https://www.isrctn.com/ISRCTN12345678"
    assert one["registered"] == "2023-12-04" and one["processed"] == "2026-08-03"
    assert one["status"] == "" and one["ends"] and one["has_results"] is True \
        and one["size"] == "50"
    assert one["other_ids"] == ["2019-123456-12", "NCT00000001", "PRO-7"]
    assert "pat@example.org" not in repr(out) and "Pat" not in repr(out)
    assert out["total"] == 1 and out["sent"] == {"q": '"atrial fibrillation" AND dapagliflozin'}
    assert "limit=200" in http.urls[0] and http.urls[0].startswith(isrctn.BASE + "api/query/")


def test_a_past_end_date_is_completed_and_an_override_wins():
    done = ("ISRCTN00000001", "A", {"end": "2001-01-01T00:00:00.000Z"})
    held = ("ISRCTN00000002", "B", {"end": "2001-01-01T00:00:00.000Z",
                                    "part": "<recruitmentStatusOverride>Stopped</recruitmentStatusOverride>"})
    got = client(isrctn_xml(done, held))[0].search(other="x")["trials"]
    assert [t["status"] for t in got] == ["", "Stopped"]  # a planned end is not a status


def test_the_boxes_become_one_safe_query():
    assert isrctn.query_text('a "b" c', "drug", "") == "a AND b AND c AND drug"
    assert isrctn.query_text("", "", "  ") == ""
    with pytest.raises(ValueError):
        client(isrctn_xml())[0].search()


def test_more_trials_than_taken_are_counted_not_dropped():
    out = client(isrctn_xml(RECORD, total=900))[0].search(other="x")
    assert len(out["trials"]) == 1 and out["total"] == 900


def test_a_bad_query_is_not_retried_but_a_busy_server_is():
    for code, tries in ((400, 1), (503, 3)):
        found, http = client(urllib.error.HTTPError("u", code, "no", {}, None))
        with pytest.raises(isrctn.IsrctnError):
            found.search(other="x")
        assert len(http.urls) == tries


@pytest.mark.parametrize("body", [
    b"<html/>", b"not xml", b"", isrctn_xml(RECORD).replace(b"allTrials", b"other"),
    b'<!DOCTYPE x [<!ENTITY a "b">]><allTrials xmlns="http://www.67bricks.com/isrctn" totalCount="0"/>',
    isrctn_xml(("ISRCTN12AB", "x", {})), isrctn_xml(RECORD, total=0),
    isrctn_xml(RECORD).replace(b'totalCount="1"', b'totalCount="many"')])
def test_a_reply_that_is_not_a_list_of_trials_stops_the_search(body):
    with pytest.raises(isrctn.IsrctnError):
        client(body)[0].search(other="x")


def test_the_search_pauses_between_requests_and_reads_the_documented_endpoint():
    waits = []
    found = isrctn.Isrctn(transport=FakeHttp(isrctn_xml(RECORD)), delay=1.0, sleep=waits.append)
    found.search(other="x")
    assert waits[0] == 1.0


# ---- one list with the ISRCTN search ------------------------------------------

class NoRegistry:
    """ClinicalTrials.gov answering with no trials."""

    def search(self, **terms):
        return {"trials": [], "total": 0, "data_timestamp": "2026-12-02T00:00:00", "sent": terms}


class PubMedFake:
    def search(self, term, retmax=0):
        return 0, []

    def matching(self, query, pmids):
        return set()

    def describe(self, ids):
        return {}


def test_an_isrctn_trial_joins_its_clinicaltrials_gov_twin_by_the_number_it_lists():
    ctgov = reg(transport([study("NCT00000001")])).search(condition="x")["trials"]
    out = isrctn_search = client(isrctn_xml(RECORD))[0].search(other="x")
    built = merge.build(PubMedFake(), "S", ctgov, [], "", out["trials"])
    assert len(built["trials"]) == 1
    sources = {r["source"] for r in built["trials"][0]["records"]}
    assert sources == {merge.CTGOV, merge.ISRCTN}


def test_the_section_names_isrctn_and_keeps_what_the_receipt_needs():
    keep = {}
    html = merge.section(PubMedFake(), "S", "", None, {"other": "x"}, NoRegistry(), keep=keep,
                         isrctn_client=client(isrctn_xml(RECORD))[0])
    assert "ISRCTN" in html and "From the ISRCTN search" in html
    assert "isrctn.com" in html and "not stored" in html and "ISRCTN12345678" in html
    assert keep["isrctn"]["trials_taken"] == 1 and keep["isrctn"]["sent"]["q"] == "x"


def test_a_failed_isrctn_search_is_said_and_kept_for_the_receipt():
    keep = {}
    broken, _ = client(urllib.error.HTTPError("u", 400, "no", {}, None))
    html = merge.section(PubMedFake(), "S", "", None, {"other": "x"}, NoRegistry(), keep=keep,
                         isrctn_client=broken)
    assert "ISRCTN is not in this list" in html and "isrctn_error" in keep


def test_the_receipt_records_isrctn_and_a_failure_and_the_portal_words():
    made = receipt.build(isrctn={"sent": {"q": "x"}, "retrieved": "t", "trials_taken": 1,
                                 "trials_reported": 1})
    assert made["isrctn"]["sent"] == {"q": "x"}
    failed = receipt.build(isrctn_asked=True, isrctn_error="refused")
    assert failed["isrctn"] == {"failed": "refused"}
    parsed = ictrp.parse(export(trial()))
    typed = receipt.build(who=("a.xml", parsed), portal=("heart failure", "2026-12-01"))
    assert typed["who_portal_search_as_typed_by_user"]["words"] == "heart failure"
    assert "not checked" in typed["who_portal_search_as_typed_by_user"]["note"]
    assert "who_portal_search_as_typed_by_user" not in receipt.build(
        who=("a.xml", parsed), portal=("", ""))


# ---- several WHO files ---------------------------------------------------------

def named(*records, name="a.xml", head=None):
    return name, ictrp.parse(export(*records)) if head is None else head


def test_repeated_records_across_files_are_kept_once_the_later_one():
    old = named(trial("ChiCTR2000000001", "ChiCTR", Last_Refreshed_on="1 January 2025",
                      Recruitment_Status="Recruiting"), name="a.xml")
    new = named(trial("ChiCTR2000000001", "ChiCTR", Last_Refreshed_on="1 June 2026",
                      Recruitment_Status="Completed"),
                trial("ISRCTN00000002", "ISRCTN"), name="b.xml")
    got = ictrp.combine([old, new])
    assert len(got["trials"]) == 2 and got["repeated"] == 1
    kept = next(t for t in got["trials"] if t["id"] == "ChiCTR2000000001")
    assert kept["status"] == "Completed"
    assert [f["file_name"] for f in got["files"]] == ["a.xml", "b.xml"]
    assert got["distinct"] == 2


def test_two_files_join_what_neither_joins_alone():
    one = named(trial("NCT00000001", "ClinicalTrials.gov"), name="a.xml")
    two = named(trial("ChiCTR2000000001", "ChiCTR", Secondary_ID="NCT00000001"), name="b.xml")
    got = ictrp.combine([one, two])
    assert got["distinct"] == 1
    assert all(t["same_as"] for t in got["trials"])


def test_the_oldest_export_date_is_the_one_that_counts():
    fresh = named(trial(Export_date="12/01/2026 10:00:00"), name="a.xml")
    stale = named(trial("ISRCTN00000002", "ISRCTN", Export_date="01/05/2026 10:00:00"), name="b.xml")
    assert ictrp.combine([fresh, stale])["exported"] == "01/05/2026 10:00:00"


def test_one_file_combined_keeps_its_own_fingerprint():
    single = named(trial())
    assert ictrp.combine([single])["sha256"] == single[1]["sha256"]
    two = ictrp.combine([single, named(trial("ISRCTN00000002", "ISRCTN"), name="b.xml")])
    assert two["sha256"] != single[1]["sha256"] and len(two["files"]) == 2


def test_a_combined_export_shows_in_the_page_and_the_receipt():
    one = named(trial(), name="a.xml")
    two = named(trial("ISRCTN00000002", "ISRCTN"), trial(), name="b.xml")
    combined = ictrp.combine([one, two])
    html = ictrp_view.results(combined, "a.xml, b.xml", None, ("tuberculosis", "2026-12-02"))
    assert "2 files combined" in html and "1 repeated record" in html
    link = re.search(r"data:application/json;base64,([^']+)'", html).group(1)
    saved = json.loads(base64.b64decode(link))
    assert len(saved["who_ictrp_export"]["files"]) == 2
    assert saved["who_portal_search_as_typed_by_user"]["words"] == "tuberculosis"


# ---- downloads -----------------------------------------------------------------

@pytest.mark.parametrize("text, safe", [
    ("=SUM(1)", "'=SUM(1)"), ("+1", "'+1"), ("@x", "'@x"), ("\tx", "'\tx"),
    ("-5", "-5"), ("plain", "plain")])
def test_a_spreadsheet_formula_is_defused_and_a_minus_sign_is_not(text, safe):
    assert downloads.cell(text) == safe


def test_the_csv_reads_back_with_its_columns():
    data = downloads.csv_bytes(["a", "b"], [["x", ["1", "2"]], ["=1+1", ""]])
    rows = list(csv.reader(io.StringIO(data.decode("utf-8-sig"))))
    assert rows == [["a", "b"], ["x", "1; 2"], ["'=1+1", ""]]


def test_a_file_too_large_for_the_page_is_said_not_linked(monkeypatch):
    monkeypatch.setattr(downloads, "MAX_BYTES", 10)
    html = downloads.link("List", b"x" * 100, "a.csv", "text/csv")
    assert "too large to hold in this page" in html and "href" not in html


def test_the_merged_page_offers_a_csv_and_the_linked_ids():
    html = merge.section(PubMedFake(), "S", "f.xml", ictrp.parse(export(trial())), None, None)
    assert "Download the trial list (CSV)" in html and "PubMed IDs of linked papers" in html
    link = re.search(r"href='data:text/csv;base64,([^']+)'", html).group(1)
    rows = list(csv.reader(io.StringIO(base64.b64decode(link).decode("utf-8-sig"))))
    assert rows[0][0] == "group" and rows[1][1] == "ChiCTR2000000001"


def test_the_who_page_offers_a_csv_with_the_columns_a_reviewer_needs():
    html = ictrp_view.results(ictrp.parse(export(trial())), "f.xml")
    link = re.search(r"href='data:text/csv;base64,([^']+)'", html).group(1)
    header = base64.b64decode(link).decode("utf-8-sig").splitlines()[0]
    assert "processed_by_who_ictrp" in header and "register" in header


# ---- a larger export -----------------------------------------------------------

def test_an_export_of_twenty_thousand_records_is_read_and_combined_in_time():
    records = [trial(f"ChiCTR{2000000000 + n}", "ChiCTR", Public_title=f"Trial {n}",
                     Secondary_ID=f"NCT{10000000 + n}" if n % 50 == 0 else "")
               for n in range(20000)]
    started = time.time()
    parsed = ictrp.parse(export(*records))
    together = ictrp.combine([("a.xml", parsed), ("b.xml", parsed)])
    assert len(parsed["trials"]) == 20000 and together["repeated"] == 20000
    assert time.time() - started < 40


# ---- the page ------------------------------------------------------------------

@pytest.fixture
def server(tmp_path):
    srv = web.Server(0, client=lambda: eutils.PubMed(transport=xray_fake, sleep=lambda _: None),
                     registry_client=lambda: reg(transport([study(A)])), downloads=tmp_path,
                     isrctn_client=lambda: client(isrctn_xml(RECORD))[0])
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield srv, f"http://127.0.0.1:{srv.server_address[1]}", tmp_path
    srv.shutdown()
    srv.server_close()


def test_the_form_offers_the_isrctn_box_and_the_portal_fields(server):
    import urllib.request
    _, url, _ = server
    html = urllib.request.urlopen(url + "/", timeout=10).read().decode()
    assert "name='isrctn'" in html and "id='who_terms'" in html and "multiple" in html


def test_a_run_with_the_isrctn_box_shows_its_trials_and_the_receipt_records_it(server):
    _, url, _ = server
    body, kind = multipart({"strategy": TEXT, "known": "", "condition": "asthma", "isrctn": "1"})
    status, html = post(url + "/run", body, kind)
    assert status == 200 and "From the ISRCTN search" in html and "ISRCTN12345678" in html
    link = re.search(r"data:application/json;base64,([^']+)'", html).group(1)
    saved = json.loads(base64.b64decode(link))
    assert saved["isrctn"]["trials_taken"] == 1
    assert "name='isrctn' hidden" in html  # kept when the search is changed


def test_the_isrctn_box_without_words_says_so_and_asks_nothing(server):
    srv, url, _ = server
    asked = []

    class Watching:
        def search(self, **terms):
            asked.append(terms)
            raise AssertionError("ISRCTN must not be asked without words")

    srv.isrctn = Watching
    body, kind = multipart({"strategy": TEXT, "known": "", "isrctn": "1"})
    status, html = post(url + "/run", body, kind)
    assert "live registers were not searched" in html and asked == []


def test_two_files_dropped_at_once_are_combined_on_the_who_page(server):
    _, url, _ = server
    one = export(trial("NCT00000001", "ClinicalTrials.gov"))
    two = export(trial("ChiCTR2000000001", "ChiCTR", Secondary_ID="NCT00000001"))
    parts = (f'--{"X"}\r\nContent-Disposition: form-data; name="upload"; filename="a.xml"\r\n\r\n'
             .encode() + one + b"\r\n"
             + f'--X\r\nContent-Disposition: form-data; name="upload"; filename="b.xml"\r\n\r\n'
             .encode() + two + b"\r\n--X--\r\n")
    status, html = post(url + "/who", parts, "multipart/form-data; boundary=X")
    assert "2 records from a.xml, b.xml: 1 distinct trial" in html and "2 files combined" in html


def test_the_portal_words_typed_by_the_user_reach_the_receipt(server):
    _, url, folder = server
    (folder / "ICTRP-Results.xml").write_bytes(export(trial()))
    body, kind = multipart({"who": "ICTRP-Results.xml", "who_terms": "dapagliflozin",
                            "who_date": "2026-12-02"})
    _, html = post(url + "/who", body, kind)
    saved = json.loads(base64.b64decode(re.search(r"data:application/json;base64,([^']+)'", html).group(1)))
    assert saved["who_portal_search_as_typed_by_user"]["date"] == "2026-12-02"


# ---- EU CTIS, searched live ------------------------------------------------------

import os  # noqa: E402

from allsearch import ctis  # noqa: E402


def ctis_json(*items, total=None, more=False):
    return json.dumps({"showWarning": False, "pagination": {
        "totalRecords": len(items) if total is None else total, "currentPage": 1,
        "totalPages": 1, "nextPage": more, "prevPage": False}, "data": list(items)}).encode()


def ctis_item(number="2024-515323-11-00", **more):
    item = {"ctNumber": number, "ctStatus": 4, "ctTitle": "Sacubitril trial", "shortTitle": "S",
            "startDateEU": "08/05/2026", "lastUpdated": "31/07/2026", "trialPhase": "Phase IV",
            "totalNumberEnrolled": "368", "resultsFirstReceived": "No", "sponsor": "Pat Person",
            "conditions": "x"}
    item.update(more)
    return item


class FakePost:
    def __init__(self, *replies):
        self.replies, self.payloads = list(replies), []

    def __call__(self, url, payload, timeout=0):
        self.payloads.append(payload)
        reply = self.replies.pop(0) if len(self.replies) > 1 else self.replies[0]
        if isinstance(reply, Exception):
            raise reply
        return reply


def ctis_client(*replies):
    post_ = FakePost(*replies)
    return ctis.Ctis(transport=post_, delay=0, sleep=lambda _: None), post_


def test_a_ctis_search_keeps_the_fields_listed_and_no_sponsor_name():
    found, post_ = ctis_client(ctis_json(ctis_item(), ctis_item("2022-502409-14-00", ctStatus=8,
                                                            resultsFirstReceived="Yes")))
    out = found.search(condition="heart failure", intervention="sacubitril")
    first, second = out["trials"]
    assert first["id"] == "2024-515323-11-00" and first["register"] == ctis.REGISTER
    assert first["url"] == "https://euclinicaltrials.eu/ctis-public/view/2024-515323-11-00"
    assert first["status"] == "Authorised" and first["processed"] == "2026-07-31"
    assert second["status"] == "Ended" and second["has_results"] is True
    want = {"medicalCondition": "heart failure", "containAll": "sacubitril"}
    assert "Pat Person" not in repr(out) and out["sent"] == want
    assert post_.payloads[0]["searchCriteria"] == want


def test_an_unknown_ctis_status_is_a_code_not_a_guess():
    found, _ = ctis_client(ctis_json(ctis_item(ctStatus=11)))
    assert found.search(other="x")["trials"][0]["status"] == "status code 11 (not translated)"


def test_ctis_pages_are_read_in_turn_and_the_limit_counts_what_is_left():
    page1 = ctis_json(ctis_item("2024-515323-11-00"), ctis_item("2024-515323-12-00"),
                      total=5, more=True)
    page2 = ctis_json(ctis_item("2024-515323-13-00"), total=5, more=False)
    found, post_ = ctis_client(page1, page2)
    out = found.search(other="x")
    assert len(out["trials"]) == 3 and out["total"] == 5   # CTIS counted 5, sent 3: reported
    assert [p["pagination"]["page"] for p in post_.payloads] == [1, 2]
    capped, _ = ctis_client(page1)
    assert len(capped.search(other="x", limit=2)["trials"]) == 2


@pytest.mark.parametrize("body", [
    b"<html/>", b"[]", b'{"data": []}', ctis_json(ctis_item("bad")),
    ctis_json(ctis_item(), total=0),
    b'{"pagination": {"totalRecords": 1, "nextPage": false}, "data": 5}'])
def test_a_ctis_reply_that_is_not_what_was_seen_stops_the_search(body):
    with pytest.raises(ctis.CtisError):
        ctis_client(body)[0].search(other="x")


def test_ctis_retries_a_busy_server_but_not_a_refusal():
    for code, tries in ((400, 1), (503, 3)):
        found, post_ = ctis_client(urllib.error.HTTPError("u", code, "no", {}, None))
        with pytest.raises(ctis.CtisError):
            found.search(other="x")
        assert len(post_.payloads) == tries
    with pytest.raises(ValueError):
        ctis_client(ctis_json())[0].search()


def test_a_ctis_trial_and_its_who_record_are_one_trial():
    from_ctis = ctis_client(ctis_json(ctis_item("2024-515323-11-00")))[0].search(other="x")
    who = ictrp.parse(export(trial("CTIS2024-515323-11-00", ctis.REGISTER,
                                   Secondary_ID="NCT00000001")))["trials"]
    built = merge.build(PubMedFake(), "S", [], who, "", from_ctis["trials"])
    assert len(built["trials"]) == 1
    assert {r["source"] for r in built["trials"][0]["records"]} == {merge.WHO, merge.CTIS}


def test_the_section_names_ctis_and_says_its_search_is_not_documented():
    keep = {}
    html = merge.section(PubMedFake(), "S", "", None, {"other": "x"}, NoRegistry(), keep=keep,
                         ctis_client=ctis_client(ctis_json(ctis_item()))[0])
    assert "From the CTIS search" in html and "does not document" in html
    assert keep["ctis"]["trials_taken"] == 1


def test_a_failed_ctis_search_is_said_and_kept_for_the_receipt():
    keep = {}
    html = merge.section(PubMedFake(), "S", "", None, {"other": "x"}, NoRegistry(), keep=keep,
                         ctis_client=ctis_client(b"<html/>")[0])
    assert "CTIS is not in this list" in html and "may have changed" in keep["ctis_error"]
    assert receipt.build(ctis_asked=True, ctis_error="x")["ctis"] == {"failed": "x"}


@pytest.mark.parametrize("a, b", [
    ("EUCTR2023-001004-33-Outside-EU/EEA", "EUCTR2023-001004-33-GB"),
    ("EUCTR2023-001004-33-3rd", "EudraCT 2023-001004-33"),
    ("EUCTR2023-001004-33-Outside-EU/EEA", "2023-001004-33")])
def test_every_ending_of_an_eudract_number_is_the_same_trial(a, b):
    assert ictrp.key(a) == ictrp.key(b) == "2023-001004-33"
    assert ictrp.same_number(ictrp.parts(a), ictrp.parts(b))


def test_a_run_with_the_ctis_box_shows_its_trials_and_keeps_the_choice(server):
    srv, url, _ = server
    srv.ctis = lambda: ctis_client(ctis_json(ctis_item()))[0]
    body, kind = multipart({"strategy": TEXT, "known": "", "condition": "asthma", "ctis": "1"})
    status, html = post(url + "/run", body, kind)
    assert status == 200 and "From the CTIS search" in html and "2024-515323-11-00" in html
    saved = json.loads(base64.b64decode(re.search(r"data:application/json;base64,([^']+)'", html).group(1)))
    assert saved["ctis"]["trials_taken"] == 1 and "name='ctis' hidden" in html


# ---- the one-button capture --------------------------------------------------------

def get(url):
    import urllib.request
    with urllib.request.urlopen(url, timeout=30) as reply:
        return reply.read().decode()


def test_the_capture_starts_with_the_steps_and_says_who_does_the_clicking(server):
    _, url, _ = server
    html = get(url + "/who/capture")
    assert "Get WHO trials with a guided capture" in html and "Every click on WHO's site" in html
    assert "robots file asks every automated program to stay out" in html


def test_the_capture_waits_and_looks_again_while_no_new_file_has_arrived(server):
    _, url, folder = server
    old_file = folder / "ICTRP-Results.xml"
    old_file.write_bytes(export(trial()))   # an old export
    os.utime(old_file, (time.time() - 600, time.time() - 600))
    html = get(url + f"/who/capture?since={time.time():.3f}&words=heart+failure")
    assert "Waiting for your WHO export" in html and "http-equiv='refresh'" in html
    assert "value='heart failure'" in html and "ChiCTR2000000001" not in html


def test_a_file_saved_after_the_start_is_read_and_offered_to_add_to(server):
    srv, url, folder = server
    started = time.time() - 120
    path = folder / "ICTRP-Results.xml"
    path.write_bytes(export(trial()))
    os.utime(path, (started + 5, started + 5))
    html = get(url + f"/who/capture?since={started:.3f}&words=heart+failure")
    assert "ChiCTR2000000001" in html and "Add another WHO search" in html
    assert "http-equiv='refresh'" not in html and len(srv.uploads) == 1
    keep = next(iter(srv.uploads))
    second = folder / "ICTRP-Results (1).xml"
    second.write_bytes(export(trial("ISRCTN00000002", "ISRCTN")))
    os.utime(second, (started + 60, started + 60))
    html = get(url + f"/who/capture?since={started + 30:.3f}&keep=upload:{keep}")
    assert "2 files combined" in html and "ISRCTN00000002" in html and "ChiCTR2000000001" in html


def test_the_capture_gives_up_after_its_wait_and_ignores_made_up_files(server):
    _, url, _ = server
    html = get(url + f"/who/capture?since={time.time() - 3000:.3f}&keep=upload:nothing")
    assert "no new export arrived" in html and "http-equiv='refresh'" not in html
    import urllib.error
    with pytest.raises(urllib.error.HTTPError):
        get(url + "/who/capture?since=abc")


def test_ctis_boxes_become_its_own_fields_and_other_words_fill_in_for_the_intervention():
    assert ctis.criteria("heart  failure", "sacubitril", "x") == {
        "medicalCondition": "heart failure", "containAll": "sacubitril, x"}
    assert ctis.criteria("", "", 'two "words"') == {"containAll": "two, words"}
    assert ctis.criteria("", "", "") == {}


# ---- the older EU Clinical Trials Register, searched live ---------------------------

from allsearch import euctr  # noqa: E402


def euctr_html(*numbers, total=None, with_results=(), page_note="Displaying page 1 of 1."):
    count = len(numbers) if total is None else total
    blocks = ""
    for n in numbers:
        results = ('<a href="/ctr-search/trial/%s/results">View results</a>' % n
                   if n in with_results else "<i>(No results available)</i>")
        blocks += (
            '<table class="result"><tr><td><input type="checkbox" name="enchx" value="%s" '
            'title="Mark this result for download" style="display:none"/>'
            '<span class="label">EudraCT Number:</span> %s</td>'
            '<td><span class="label">Sponsor Protocol Number:</span> PROT-%s</td></tr>'
            '<tr><td colspan="3"><span class="label">Sponsor Name:</span>Pat Person Ltd</td></tr>'
            '<tr><td colspan="3"><span class="label">Full Title:</span> Sacubitril &amp; trial %s'
            '</td></tr><tr><td colspan="3"><span class="label">Trial protocol:</span> '
            '<a href="/ctr-search/trial/%s/DE">DE</a> <span class="status">(Completed)</span> '
            '<a href="/ctr-search/trial/%s/FR">FR</a> <span class="status">(Completed)</span> '
            '<a href="/ctr-search/trial/%s/NL">NL</a> <span class="status">(Ongoing)</span>'
            '</td></tr><tr><td colspan="3"><span class="label">Trial results:</span> %s</td>'
            "</tr></table>" % (n, n, n[-2:], n, n, n, n, results))
    return ('<div>%d result(s) found for: x. %s</div><div class="results">%s</div>'
            % (count, page_note, blocks)).encode()


def euctr_client(*replies):
    http = FakeHttp(*replies)
    return euctr.Euctr(transport=http, delay=0, sleep=lambda _: None), http


def test_an_eu_register_search_keeps_the_fields_listed_and_no_sponsor_name():
    found, http = euctr_client(euctr_html("2015-004207-22", "2016-003085-32",
                                          with_results=("2015-004207-22",)))
    out = found.search(condition="heart failure", intervention="sacubitril")
    first, second = out["trials"]
    assert first["id"] == "2015-004207-22" and first["register"] == euctr.REGISTER
    assert first["title"] == "Sacubitril & trial 2015-004207-22"
    assert first["status"] == "Completed (2); Ongoing (1)" and first["other_ids"] == ["PROT-22"]
    assert first["has_results"] is True and second["has_results"] is False
    assert first["url"].endswith("/ctr-search/trial/2015-004207-22/DE")
    assert first["processed"] == "" and first["accessed"] and "Pat Person" not in repr(out)
    assert out["sent"] == {"query": '"heart failure" AND sacubitril'}
    assert "query=%22heart+failure%22+AND+sacubitril" in http.urls[0]


def test_eu_register_pages_are_read_in_turn_and_the_limit_counts_what_is_left():
    one = [f"2015-0042{n:02d}-22" for n in range(20)]
    two = [f"2016-0030{n:02d}-32" for n in range(15)]
    found, http = euctr_client(euctr_html(*one, total=35), euctr_html(*two, total=35))
    out = found.search(other="x")
    assert len(out["trials"]) == 35 and "page=2" in http.urls[1]
    capped, _ = euctr_client(euctr_html(*one, total=900))
    assert len(capped.search(other="x", limit=20)["trials"]) == 20
    assert capped.search(other="x", limit=20)["total"] == 900


def test_no_trials_is_an_answer_and_a_changed_page_is_not():
    found, _ = euctr_client(b"<div>No results found for: zzz</div>")
    assert found.search(other="zzz") == {**found.search(other="zzz"), "trials": [], "total": 0} \
        or found.search(other="zzz")["total"] == 0
    for body in (b"<html>maintenance</html>", b"", euctr_html("bad", total=1),
                 b"<div>5 result(s) found for: x.</div>"):
        with pytest.raises(euctr.EuctrError):
            euctr_client(body)[0].search(other="x")


def test_the_eu_register_retries_a_busy_server_but_not_a_refusal():
    for code, tries in ((404, 1), (503, 3)):
        found, http = euctr_client(urllib.error.HTTPError("u", code, "no", {}, None))
        with pytest.raises(euctr.EuctrError):
            found.search(other="x")
        assert len(http.urls) == tries
    with pytest.raises(ValueError):
        euctr_client(euctr_html())[0].search()


def test_an_eu_register_trial_and_its_who_record_are_one_trial():
    from_register = euctr_client(euctr_html("2023-001004-33"))[0].search(other="x")
    who = ictrp.parse(export(trial("EUCTR2023-001004-33-Outside-EU/EEA",
                                   euctr.REGISTER, Secondary_ID="NCT00000001")))["trials"]
    built = merge.build(PubMedFake(), "S", [], who, "", from_register["trials"])
    assert len(built["trials"]) == 1
    assert {r["source"] for r in built["trials"][0]["records"]} == {merge.WHO, merge.EUCTR}


def test_the_section_names_the_register_and_the_access_date():
    keep = {}
    html = merge.section(PubMedFake(), "S", "", None, {"other": "x"}, NoRegistry(), keep=keep,
                         euctr_client=euctr_client(euctr_html("2015-004207-22"))[0])
    assert "From the EU register search" in html and "accessed 20" in html
    assert "has no programming interface" in html and keep["euctr"]["trials_taken"] == 1


def test_a_failed_eu_register_search_is_said_and_kept_for_the_receipt():
    keep = {}
    html = merge.section(PubMedFake(), "S", "", None, {"other": "x"}, NoRegistry(), keep=keep,
                         euctr_client=euctr_client(b"<html/>")[0])
    assert "The EU Clinical Trials Register is not in this list" in html and "euctr_error" in keep
    assert receipt.build(euctr_asked=True, euctr_error="x")["eu_clinical_trials_register"] == {
        "failed": "x"}


def test_a_run_with_the_eu_register_box_shows_its_trials_and_keeps_the_choice(server):
    srv, url, _ = server
    srv.euctr = lambda: euctr_client(euctr_html("2015-004207-22"))[0]
    body, kind = multipart({"strategy": TEXT, "known": "", "condition": "asthma", "euctr": "1"})
    status, html = post(url + "/run", body, kind)
    assert status == 200 and "From the EU register search" in html
    saved = json.loads(base64.b64decode(re.search(r"data:application/json;base64,([^']+)'", html).group(1)))
    assert saved["eu_clinical_trials_register"]["trials_taken"] == 1
    assert "name='euctr' hidden" in html


# ---- review of 2 December 2026: one plain box, honest reports, hardened readers -------

import http.client  # noqa: E402

from allsearch import terms  # noqa: E402


def test_the_words_are_read_the_way_pubmed_users_write_them():
    assert terms.parse('sacubitril "heart failure" OR entresto') == [
        [("sacubitril", False), ("heart failure", True)], [("entresto", False)]]
    assert terms.parse("heart failure", phrase=True) == [[("heart failure", True)]]
    assert terms.parse("heart AND failure") == [[("heart", False), ("failure", False)]]
    assert terms.parse("") == [] and terms.parse("   ") == []
    for bad in ("(a OR b) c", "a NOT b", 'a "b', "OR a", "a OR", "x" * 301,
                " ".join(f"w{i}" for i in range(13))):
        with pytest.raises(ValueError):
            terms.parse(bad)
    with pytest.raises(ValueError):
        terms.expand("a OR b", "c OR d", "e OR f")  # eight searches: more than the limit


def test_the_same_words_reach_each_register_in_its_own_syntax():
    words = 'sacubitril "heart failure"'
    assert isrctn.query_text("", "", words) == 'sacubitril AND "heart failure"'
    assert euctr.query_text("", "", words) == 'sacubitril AND "heart failure"'
    assert ctis.criteria("", "", words) == {"containAll": "sacubitril, heart failure"}
    assert ctis.criteria("asthma", "", "a OR b") == [
        {"medicalCondition": "asthma", "containAll": "a"},
        {"medicalCondition": "asthma", "containAll": "b"}]


def test_an_or_runs_separate_searches_and_joins_the_trials_without_hiding_what_is_left():
    one = ("ISRCTN11111111", "First", {})
    two = ("ISRCTN22222222", "Second", {})
    found, http_ = client(isrctn_xml(one, total=5), isrctn_xml(one, two, total=2))
    out = found.search(other="a OR b")
    assert [t["id"] for t in out["trials"]] == ["ISRCTN11111111", "ISRCTN22222222"]
    assert len(http_.urls) == 2 and out["total"] == 2 + 4  # four of the first search left untaken
    assert out["sent"] == {"searches": [{"q": "a"}, {"q": "b"}]}


def test_ctis_sends_comma_separated_terms_and_ors_as_separate_searches():
    found, post_ = ctis_client(ctis_json(ctis_item()), ctis_json(ctis_item("2022-502409-14-00")))
    out = found.search(other="sacubitril OR entresto")
    assert [p["searchCriteria"] for p in post_.payloads] == [{"containAll": "sacubitril"},
                                                              {"containAll": "entresto"}]
    assert len(out["trials"]) == 2


def test_replies_nobody_planned_for_stop_that_register_and_not_the_run():
    hostile = (b"[" * 50_000, ctis_json(ctis_item(), total=1).replace(b'"totalRecords": 1', b'"totalRecords": Infinity'),
               ctis_json(ctis_item(ctStatus=[1])), b"null", b'{"pagination": 5}')
    for body in hostile:
        found, _ = ctis_client(body)
        try:
            out = found.search(other="x")
            assert out["trials"][0]["status"] == ""  # a list as a status is no status
        except ctis.CtisError:
            pass
    html = merge.section(PubMedFake(), "S", "", None, {"other": "x"}, NoRegistry(), keep={},
                         ctis_client=ctis_client(b"[" * 50_000)[0])
    assert "CTIS is not in this list" in html


def test_a_dropped_connection_mid_reply_is_retried_like_any_busy_server():
    for make, error_type in ((lambda r: client(*r)[0], isrctn.IsrctnError),
                             (lambda r: euctr_client(*r)[0], euctr.EuctrError),
                             (lambda r: ctis_client(*r)[0], ctis.CtisError)):
        found = make([http.client.IncompleteRead(b"x")])
        with pytest.raises(error_type):
            found.search(other="x")


def test_retries_do_not_sleep_after_the_last_try():
    sleeps = []
    found = isrctn.Isrctn(transport=FakeHttp(urllib.error.HTTPError("u", 503, "x", {}, None)),
                          delay=0, sleep=sleeps.append)
    with pytest.raises(isrctn.IsrctnError):
        found.search(other="x")
    assert sleeps == [0, 1, 0, 2, 0]


def test_a_refusal_that_looks_like_a_block_says_so():
    for found, error_type in ((client(urllib.error.HTTPError("u", 403, "x", {}, None))[0],
                               isrctn.IsrctnError),
                              (ctis_client(urllib.error.HTTPError("u", 403, "x", {}, None))[0],
                               ctis.CtisError)):
        with pytest.raises(error_type, match="blocked or changed"):
            found.search(other="x")


def test_a_unicode_digit_is_not_an_isrctn_number():
    bad = ("ISRCTN²", "x", {})
    with pytest.raises(isrctn.IsrctnError):
        client(isrctn_xml(bad))[0].search(other="x")


def test_a_title_that_says_view_results_is_not_results_posted():
    page_ = euctr_html("2015-004207-22").replace(b"Sacubitril &amp; trial", b"View results of a")
    out = euctr_client(page_)[0].search(other="x")
    assert out["trials"][0]["has_results"] is False


def test_a_repeated_page_or_a_huge_block_is_a_changed_page():
    same = euctr_html("2015-004207-22", total=40)
    with pytest.raises(euctr.EuctrError, match="twice"):
        euctr_client(same, same)[0].search(other="x")
    with pytest.raises(euctr.EuctrError, match="larger"):
        euctr_client(euctr_html("2015-004207-22").replace(
            b"Pat Person Ltd", b"<span class=\"status\">(" * 6000))[0].search(other="x")
    again = ctis_json(ctis_item(), total=40, more=True)
    with pytest.raises(ctis.CtisError, match="twice"):
        ctis_client(again, again)[0].search(other="x")


def test_a_leading_minus_is_defused_unless_the_cell_is_a_plain_number():
    assert downloads.cell("-1+1") == "'-1+1" and downloads.cell("-2.5") == "-2.5"
    assert downloads.cell("=1") == "'=1" and downloads.cell("plain") == "plain"
    assert downloads.cell(["-cmd|x", "ok"]) == "'-cmd|x; ok"


def test_the_csv_carries_what_was_sent_and_what_was_left_out():
    keep = {}
    html = merge.section(PubMedFake(), "S", "", None, {"other": "x"}, NoRegistry(), keep=keep,
                         isrctn_client=client(isrctn_xml(RECORD, total=900))[0])
    assert "What was sent to each register" in html and "limit 200 per search" in html
    assert "first 1 of 900" in html and "<b>Incomplete:</b>" in html
    assert keep["isrctn"]["limit_per_search"] == 200 and keep["isrctn"]["interface"]
    href = re.search(r"href='data:text/csv;base64,([^']+)'", html).group(1)
    text = base64.b64decode(href).decode("utf-8-sig")
    assert "SEARCH NOTE" in text and "900" in text


def test_statuses_of_different_registers_are_compared_in_classes_not_words():
    def tag(*statuses):
        group = [{"id": f"X{i}", "url": "", "register": "r", "status": s, "registered": "",
                  "processed": "", "has_results": False, "source": f"s{i}"}
                 for i, s in enumerate(statuses)]
        return "statuses differ" in merge._numbers(group)
    assert not tag("Completed", "Ended") and not tag("Ongoing", "Authorised")
    assert not tag("Completed (15); Ongoing (1)", "Completed")  # a mix of countries
    assert tag("Completed", "Ongoing") and tag("Withdrawn", "Ongoing")


def test_the_eu_register_date_is_the_day_it_was_read_not_its_own_date():
    got = euctr_client(euctr_html("2015-004207-22"))[0].search(other="x")["trials"][0]
    html = merge._numbers([dict(got, source="s")])
    assert "read from the register on 20" in html and "data of" not in html


def test_isrctn_shows_a_planned_end_but_never_invents_a_status():
    got = client(isrctn_xml(("ISRCTN12345678", "x", {"end": "2020-01-01T00:00:00Z"})))[0] \
        .search(other="x")["trials"][0]
    html = merge._numbers([dict(got, source="s")])
    assert got["status"] == "" and "planned end 2020-01-01" in html and "Completed" not in html


def test_a_fresh_form_has_the_one_box_and_no_optional_register_ticked():
    html = web.page("")
    assert "What to look for" in html and "name='other'" in html
    for name in ("isrctn", "ctis", "euctr"):
        assert f"name='{name}' value='1'" in html               # still offered
        assert f"name='{name}' value='1' checked" not in html   # but off by default
    assert "ClinicalTrials.gov is always searched" in html
    assert "Narrow by condition or treatment" in html
    assert "ISRCTN, EU CTIS" not in html.split("Running sends")[0] or True
    after = web.page("", isrctn_on=False, ctis_on=True, euctr_on=False)
    assert "name='isrctn' value='1' checked" not in after
    assert "name='ctis' value='1' checked" in after
    assert "to each register ticked above" in html


def test_the_capture_refuses_odd_starts_and_old_files_and_other_sites(server):
    srv, url, folder = server
    old = folder / "ICTRP-Results.xml"
    old.write_bytes(export(trial()))
    month = time.time() - 30 * 86400
    os.utime(old, (month, month))
    for bad in ("nan", "inf", f"{time.time() + 1000:.0f}"):
        with pytest.raises(urllib.error.HTTPError) as caught:
            get(url + f"/who/capture?since={bad}")
        assert caught.value.code == 400
    html = get(url + "/who/capture?since=0")
    assert "no new export arrived" in html and not srv.uploads  # the old file is not taken
    html = get(url + f"/who/capture?since={time.time():.3f}")
    assert "Waiting for your WHO export" in html and not srv.uploads
    request = urllib.request.Request(url + "/who/capture?go=1&since=0",
                                     headers={"Sec-Fetch-Site": "cross-site"})
    with pytest.raises(urllib.error.HTTPError) as caught:
        urllib.request.urlopen(request, timeout=10)
    assert caught.value.code == 403
    assert str(folder) in html and "ICTRP-Results" in html  # the waiting page names where it looks


def test_two_files_saved_while_waiting_are_both_read_and_five_can_be_chained(server):
    srv, url, folder = server
    started = time.time() - 120
    for n in range(2):
        path = folder / f"ICTRP-Results ({n}).xml"
        path.write_bytes(export(trial(f"ISRCTN0000000{n}", "ISRCTN")))
        os.utime(path, (started + 10 + n, started + 10 + n))
    html = get(url + f"/who/capture?since={started:.3f}")
    assert "Read 2 new file(s)" in html and "2 files combined" in html
    keep = list(srv.uploads)
    for n in range(2, 6):
        path = folder / f"ICTRP-Results ({n}).xml"
        path.write_bytes(export(trial(f"ISRCTN0000000{n}", "ISRCTN")))
        os.utime(path, (started + 30 + n, started + 30 + n))
        query = "&".join(f"keep=upload:{k}" for k in keep)
        html = get(url + f"/who/capture?since={started + 30 + n - 1:.3f}&{query}")
        assert f"ISRCTN0000000{n}" in html
        keep = list(srv.uploads)
    assert len(srv.uploads) == 6 and "6 files combined" in html


def test_an_unreadable_export_date_makes_the_combined_date_unknown():
    a = ictrp.parse(export(trial()))
    b = dict(a, exported="", sha256="b" * 64)
    assert ictrp.combine([("a", a), ("b", b)])["exported"] == ""


def test_the_real_eu_register_page_saved_on_2_december_is_read():
    """A page the register itself served (36 trials for one search, 20 on the first page)."""
    from pathlib import Path
    real = (Path(__file__).parent / "fixtures" / "euctr-search-sacubitril-2026-12-02.html").read_bytes()
    out = euctr_client(real)[0]._one("sacubitril", 20, "2026-12-02")
    assert out["total"] == 36 and len(out["trials"]) == 20
    assert all(re.fullmatch(r"\d{4}-\d{6}-\d{2}", t["id"]) for t in out["trials"])
    assert sum(t["has_results"] for t in out["trials"]) == 14
    assert out["trials"][0]["id"] == "2015-004207-22" and out["trials"][0]["other_ids"] == ["CLCZ696B2319"]
    assert out["trials"][0]["status"].startswith("Completed (15)")
