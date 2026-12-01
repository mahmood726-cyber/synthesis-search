"""A WHO ICTRP export must be read exactly, or refused. Invented records only."""
import datetime as dt
import os
import threading
import urllib.parse
import urllib.request

import pytest

from allsearch import ictrp, ictrp_view, web


def trial(ident="ChiCTR2000000001", register="ChiCTR", **fields):
    values = {"Export_date": "12/01/2026 18:51:19", "TrialID": ident,
              "Source_Register": register + "\n    ", "Public_title": "A <b>title</b>",
              "web_address": "https://example.org/1", "Date_registration3": "20200107",
              "Last_Refreshed_on": "12 January 2026\n  ", "Contact_Email": "person@example.org",
              "Secondary_ID": "", "results_yes_no": ""}
    values.update(fields)
    body = "".join(f"<{k}>{v.replace('&', '&amp;').replace('<', '&lt;')}</{k}>"
                   for k, v in values.items())
    return f"<Trial>{body}</Trial>"


def export(*trials, head="<?xml version='1.0' encoding='UTF-8' ?>\r\n"):
    return (head + "<Trials_downloaded_from_ICTRP>" + "".join(trials)
            + "</Trials_downloaded_from_ICTRP>").encode()


def test_a_record_is_read_and_contact_details_are_not():
    got = ictrp.parse(export(trial()))
    record = got["trials"][0]
    assert got["exported"] == "12/01/2026 18:51:19"
    assert record["register"] == "ChiCTR" and record["registered"] == "2020-01-07"
    assert record["processed"] == "12 January 2026" and record["has_results"] is False
    assert "person@example.org" not in repr(got)


def test_a_link_that_is_not_a_web_address_is_dropped():
    record = ictrp.parse(export(trial(web_address="javascript:alert(1)")))["trials"][0]
    assert record["url"] == ""


def test_two_registrations_that_name_each_other_are_noted():
    got = ictrp.parse(export(trial("NCT00000001", "ClinicalTrials.gov"),
                             trial(Secondary_ID="nct00000001;ABC")))["trials"]
    assert got[1]["same_as"] == ["NCT00000001"]
    assert got[0]["same_as"] == ["ChiCTR2000000001"]


def test_a_number_written_with_and_without_its_prefix_is_one_number():
    """Seen in a real export: CTIS2024-... against a listed "EU CT 2024-..."."""
    got = ictrp.parse(export(
        trial("CTIS2024-513719-28-00", "Clinical Trials Information System"),
        trial("NCT00000001", "ClinicalTrials.gov",
              Secondary_ID="2024-513719-28-00;EU CT 2024-513719-28-00")))["trials"]
    assert got[0]["same_as"] == ["NCT00000001"]
    [(group, why)] = ictrp.joined(got)
    assert len(group) == 2 and "lists 2024-513719-28-00" in why[0]


@pytest.mark.parametrize("a, b", [
    ("CTIS2024-513719-28-00", "EU CT 2024-513719-28"),
    ("EUCTR2008-001234-12-GB", "EudraCT 2008-001234-12"),
    ("ChiCTR-2000033524", "chictr2000033524"),
    ("JPRN-UMIN000042603", "UMIN000042603")])
def test_the_same_number_written_two_ways(a, b):
    assert ictrp.key(a) == ictrp.key(b)


def test_country_copies_of_one_trial_are_joined():
    got = ictrp.parse(export(trial("EUCTR2008-001234-12-GB", "EU"),
                             trial("EUCTR2008-001234-12-DE", "EU")))["trials"]
    assert len(ictrp.joined(got)) == 1


def test_like_titles_sizes_and_shared_other_codes_join_nothing():
    got = ictrp.parse(export(
        trial("ACTRN12621000684820", "ANZCTR", Secondary_ID="Nil known;GRANT-1"),
        trial("ACTRN12621000685819", "ANZCTR", Secondary_ID="Nil known;GRANT-1")))["trials"]
    assert len(ictrp.joined(got)) == 2


@pytest.mark.parametrize("data", [
    b"<html></html>", b"not xml <", export(), export("<Other/>"),
    export(trial(TrialID="")), export(trial(Source_Register="")),
    export(trial(), head="<!DOCTYPE x [<!ENTITY a 'b'>]>"),
    "<Trials_downloaded_from_ICTRP/>".encode("utf-16")])
def test_anything_else_is_refused(data):
    with pytest.raises(ictrp.IctrpError):
        ictrp.parse(data)


def test_age_is_counted_from_the_export_date():
    assert ictrp.age("12/01/2026 18:51:19", dt.date(2026, 12, 11)) == 10
    assert ictrp.age("") is None


@pytest.mark.parametrize("ident, number", [
    ("EUCTR2008-001234-12-GB", "2008-001234-12"),
    ("CTIS2024-513719-28-00", "2024-513719-28-00"),
    ("JPRN-UMIN000042603", "UMIN000042603"),
    ("ISRCTN19855666", "ISRCTN19855666")])
def test_numbers_are_written_as_pubmed_carries_them(ident, number):
    assert ictrp.pubmed_number(ident) == number


class Client:
    def __init__(self, carried):
        self.carried, self.terms = carried, []

    def search(self, term, retmax=0):
        self.terms.append(term)
        return len(self.carried), list(self.carried)

    def describe(self, ids):
        return {i: {"title": "Paper", "year": "2024", "registry_ids": self.carried[i]}
                for i in ids}


def test_papers_are_linked_only_on_a_carried_number():
    trials = ictrp.parse(export(trial(), trial("ISRCTN00000002", "ISRCTN")))["trials"]
    client = Client({"7": ["CHICTR-2000000001", "CHICTR2000000001"], "8": ["NCT00000009"]})
    got = ictrp.papers(client, trials)
    assert [p["pmid"] for p in got["ChiCTR2000000001"]] == ["7"]  # once, not twice
    assert got["ISRCTN00000002"] == []
    assert '"CHICTR-2000000001"[si]' in client.terms[0]


def test_a_number_that_could_change_the_query_is_not_sent():
    client = Client({})
    ictrp.papers(client, [{"id": 'x") OR all[sb] OR ("'}])
    assert client.terms == []


def test_the_page_escapes_records_and_says_when_an_export_is_old():
    html = ictrp_view.results(ictrp.parse(export(trial(Export_date="01/01/2020 00:00:00"))),
                              "ICTRP-Results.xml")
    assert "<b>title</b>" not in html and "&lt;b&gt;title" in html
    assert "days old" in html and "WHO ICTRP" in html


@pytest.fixture
def server(tmp_path):
    (tmp_path / "ICTRP-Results.xml").write_bytes(export(trial()))
    (tmp_path / "secret.xml").write_bytes(export(trial("ISRCTN00000002", "ISRCTN")))

    def no_pubmed():
        raise AssertionError("PubMed must not be asked")

    srv = web.Server(0, client=no_pubmed, downloads=tmp_path)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_address[1]}"
    srv.shutdown()
    srv.server_close()


def fetch(url, **form):
    data = urllib.parse.urlencode(form).encode() if form else None
    with urllib.request.urlopen(url, data=data, timeout=10) as reply:
        return reply.read().decode()


def test_the_page_lists_exports_and_shows_one(server):
    listing = fetch(server + "/who")
    assert "ICTRP-Results.xml" in listing and "secret.xml" not in listing
    assert "ChiCTR2000000001" in fetch(server + "/who", file="ICTRP-Results.xml")


@pytest.mark.parametrize("name", ["secret.xml", "../secret.xml", "nothing"])
def test_only_a_listed_export_can_be_opened(server, name):
    html = fetch(server + "/who", file=name)
    assert "ISRCTN00000002" not in html and "no longer in your Downloads" in html


def test_the_newest_export_comes_first(tmp_path):
    for n, name in enumerate(("ICTRP-Results.xml", "ICTRP-Results (1).xml")):
        (tmp_path / name).write_bytes(b"x")
        os.utime(tmp_path / name, (1000 + n, 1000 + n))
    assert ictrp_view.files(tmp_path)[0].name == "ICTRP-Results (1).xml"
