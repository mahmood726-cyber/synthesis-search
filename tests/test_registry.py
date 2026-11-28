"""Registry search and study linking, without the network."""
import json
import re
import sys
import threading
import urllib.error
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import pytest

from allsearch import eutils, registry, studies, studies_view, web

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_ui import TEXT, call  # noqa: E402
from test_xray import fake as xray_fake  # noqa: E402


def study(nct, references=(), results=False, title=None):
    return {"hasResults": results, "protocolSection": {
        "identificationModule": {"nctId": nct, "briefTitle": title or f"Trial {nct}"},
        "statusModule": {"overallStatus": "COMPLETED"},
        "designModule": {"studyType": "INTERVENTIONAL",
                         "designInfo": {"allocation": "RANDOMIZED"},
                         "enrollmentInfo": {"count": 40, "type": "ACTUAL"}},
        "referencesModule": {"references": [
            {"pmid": p, "type": kind} for p, kind in references]}}}


A, B, C, D = (f"NCT0000000{n}" for n in range(1, 5))


def transport(found, total=None, size=200, seen=None):
    def get(url):
        if urlsplit(url).path.endswith("/version"):
            return json.dumps({"dataTimestamp": "2026-11-27T10:00:05"}).encode()
        query = parse_qs(urlsplit(url).query)
        if seen is not None:
            seen.append(query)
        start = int(query.get("pageToken", ["0"])[0])
        page = found[start:start + size]
        data = {"studies": page}
        if "pageToken" not in query:
            data["totalCount"] = len(found) if total is None else total
        if start + size < len(found):
            data["nextPageToken"] = str(start + size)
        return json.dumps(data).encode()
    return get


def reg(get):
    return registry.Registry(transport=get, sleep=lambda _: None)


def test_search_sends_only_what_was_given_and_reads_all_pages():
    seen = []
    found = reg(transport([study(A), study(B), study(C)], size=2, seen=seen)).search(
        condition=" caries ", other="")
    assert found["sent"] == {"query.cond": "caries"}
    assert "query.term" not in seen[0] and len(seen) == 2
    assert found["total"] == 3 and [t["nct"] for t in found["trials"]] == [A, B, C]
    assert found["data_timestamp"] == "2026-11-27T10:00:05"


def test_a_cap_is_visible_in_the_total():
    found = reg(transport([study(A), study(B), study(C)], size=2)).search(condition="x", limit=2)
    assert found["total"] == 3 and len(found["trials"]) == 2


def test_nothing_to_search_for():
    with pytest.raises(ValueError):
        reg(transport([])).search()


@pytest.mark.parametrize("bad", [
    transport([study(A)], total=5),                       # fewer trials than reported
    transport([study("NCT1")]),                           # malformed number
    transport([{"protocolSection": {}}]),                 # fields missing
    lambda url: b"<html>busy</html>",
    lambda url: b"[]",
    lambda url: json.dumps({"dataTimestamp": ""}).encode(),
])
def test_registry_fails_closed(bad):
    with pytest.raises(registry.RegistryError):
        reg(bad).search(condition="x")


def test_a_bad_query_is_not_retried_but_a_busy_server_is():
    for code, calls_expected in ((400, 1), (503, 3)):
        calls = []

        def broken(url, code=code):
            calls.append(1)
            raise urllib.error.HTTPError(url, code, "no", {}, None)
        with pytest.raises(registry.RegistryError):
            reg(broken).search(condition="x")
        assert len(calls) == calls_expected


# PubMed for linking: the search "S" retrieves papers 1 and 5.
CARRIES = {"3": [B], "5": ["NCT09999999"], "1": [A]}
IN_SEARCH = {"1", "5"}


def pubmed_fake(endpoint, params):
    if endpoint == "esearch.fcgi":
        term = params["term"]
        if "[uid]" in term:
            asked = re.findall(r"(\d+)\[uid\]", term)
            ids = [p for p in asked if p in IN_SEARCH]
        elif term == "(S) AND clinicaltrials.gov[si]":
            ids = ["1", "5"]
        else:
            wanted = re.findall(r"(NCT\d+)\[si\]", term)
            ids = [p for p, numbers in CARRIES.items() if set(numbers) & set(wanted)]
        return json.dumps({"esearchresult": {
            "count": str(len(ids)), "idlist": ids[:params["retmax"]]}}).encode()
    articles = "".join(
        f"<PubmedArticle><MedlineCitation><PMID>{p}</PMID><Article><ArticleTitle>Paper {p}"
        "</ArticleTitle><DataBankList><DataBank><DataBankName>ClinicalTrials.gov</DataBankName>"
        "<AccessionNumberList>"
        + "".join(f"<AccessionNumber>{n}</AccessionNumber>" for n in CARRIES.get(p, []))
        + "</AccessionNumberList></DataBank></DataBankList></Article></MedlineCitation>"
        "</PubmedArticle>" for p in params["id"].split(","))
    return f"<PubmedArticleSet>{articles}</PubmedArticleSet>".encode()


def trials():
    return reg(transport([
        study(A, [("1", "DERIVED"), ("2", "BACKGROUND")]),  # paper in the search
        study(B, [("4", "RESULT")], results=True),          # papers, none in the search
        study(C, [("5", "BACKGROUND")]),                    # background is not a link
    ])).search(condition="x")["trials"]


def test_trials_are_grouped_by_what_the_search_retrieved():
    out = studies.link(eutils.PubMed(transport=pubmed_fake, sleep=lambda _: None), "S", trials())
    groups = {k: [t["nct"] for t in v] for k, v in out["groups"].items()}
    assert groups == {"retrieved": [A], "not_retrieved": [B], "no_paper": [C]}
    first = out["groups"]["retrieved"][0]["papers"]
    assert [p["pmid"] for p in first] == ["1"]              # the background paper is absent
    assert len(first[0]["evidence"]) == 2                    # registry and PubMed agree
    assert {p["pmid"] for p in out["groups"]["not_retrieved"][0]["papers"]} == {"3", "4"}
    assert out["other_trials"] == {"NCT09999999": ["5"]}
    assert out["papers"]["4"]["title"] == "Paper 4"


def test_page_section_states_limits_and_escapes():
    found = reg(transport([study(A, title="<script>x</script>")], total=1)).search(condition="<b>")
    found["total"] = 900
    linked = studies.link(eutils.PubMed(transport=pubmed_fake, sleep=lambda _: None), "S",
                          found["trials"])
    html = studies_view.render(found, linked)
    assert "<script>" not in html and "<b>" not in html.split("Sent: <code>")[1].split("<")[0]
    assert "Incomplete" in html and "first 1 were taken" in html
    assert "Not searched" in html and "2026-11-27T10:00:05" in html


def test_linking_failure_still_lists_the_trials():
    broken = eutils.PubMed(transport=lambda *_: b"<html>", sleep=lambda _: None)
    html = studies_view.section(broken, "S", {"condition": "x"}, reg(transport([study(A)])))
    assert "Linking did not finish" in html and A in html


@pytest.fixture
def server():
    srv = web.Server(0, client=lambda: eutils.PubMed(transport=xray_fake, sleep=lambda _: None),
                     registry_client=lambda: reg(transport([study(A)])))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield srv
    srv.shutdown()
    srv.server_close()


def test_run_with_registry_terms_shows_trials_and_keeps_the_terms(server):
    status, html = call(server, "/run", {"strategy": TEXT, "known": "", "condition": "asthma"})
    assert status == 200 and "PubMed and ClinicalTrials.gov together" in html and A in html


def test_run_without_registry_terms_never_calls_the_registry(server):
    server.registry = lambda: reg(lambda url: pytest.fail("registry must not be called"))
    status, html = call(server, "/run", {"strategy": TEXT, "known": "", "condition": " "})
    assert status == 200 and "ClinicalTrials.gov together" not in html


def test_registry_failure_keeps_the_pubmed_results(server):
    server.registry = lambda: reg(lambda url: b"<html>")
    status, html = call(server, "/run", {"strategy": TEXT, "known": "", "condition": "asthma"})
    assert "ClinicalTrials.gov was not searched" in html and "Records found" in html


def test_checking_the_translation_keeps_registry_terms(server):
    _, html = call(server, "/translate", {"strategy": TEXT, "known": "",
                                          "intervention": "salbutamol' x"})
    assert "value='salbutamol&#x27; x'" in html
