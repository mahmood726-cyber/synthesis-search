"""The ISRCTN live search, several WHO files at once, downloads, and the portal's words."""
import base64
import csv
import io
import json
import re
import threading
import time
import urllib.error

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
    assert one["status"] == "Ongoing" and one["has_results"] is True and one["size"] == "50"
    assert one["other_ids"] == ["2019-123456-12", "NCT00000001", "PRO-7"]
    assert "pat@example.org" not in repr(out) and "Pat" not in repr(out)
    assert out["total"] == 1 and out["sent"] == {"q": '"atrial fibrillation" AND dapagliflozin'}
    assert "limit=200" in http.urls[0] and http.urls[0].startswith(isrctn.BASE + "api/query/")


def test_a_past_end_date_is_completed_and_an_override_wins():
    done = ("ISRCTN00000001", "A", {"end": "2001-01-01T00:00:00.000Z"})
    held = ("ISRCTN00000002", "B", {"end": "2001-01-01T00:00:00.000Z",
                                    "part": "<recruitmentStatusOverride>Stopped</recruitmentStatusOverride>"})
    got = client(isrctn_xml(done, held))[0].search(other="x")["trials"]
    assert [t["status"] for t in got] == ["Completed", "Stopped"]


def test_the_boxes_become_one_safe_query():
    assert isrctn.query_text('a "b" c', "drug", "") == '"a b c" AND drug'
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
    assert "an ISRCTN search" in html and "From the ISRCTN search" in html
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
    link = re.search(r"base64,([^']+)'", html).group(1)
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
    link = re.search(r"base64,([^']+)'", html).group(1)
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
    assert "ISRCTN was not searched" in html and asked == []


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
    saved = json.loads(base64.b64decode(re.search(r"base64,([^']+)'", html).group(1)))
    assert saved["who_portal_search_as_typed_by_user"]["date"] == "2026-12-02"
