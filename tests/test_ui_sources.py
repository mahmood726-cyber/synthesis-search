"""Europe PMC and the scoreboard on the local page."""
import json
import sys
import threading
from pathlib import Path

import pytest

from allsearch import eutils, europepmc, ovid, scoreboard_view, web, xray

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_ui import TEXT, call  # noqa: E402
from test_xray import fake as pubmed_fake  # noqa: E402


def records(_):
    rows = [{"id": "1", "source": "MED", "pmid": "1", "title": "In the search"},
            {"id": "3", "source": "MED", "pmid": "3", "title": "Missed by the search"},
            {"id": "PPR9", "source": "PPR", "title": "<script>preprint</script>"}]
    return json.dumps({"hitCount": 3, "resultList": {"result": rows}}).encode()


@pytest.fixture
def server():
    srv = web.Server(
        0, client=lambda: eutils.PubMed(transport=pubmed_fake, sleep=lambda _: None),
        europepmc_client=lambda: europepmc.EuropePMC(transport=records, sleep=lambda _: None))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield srv
    srv.shutdown()
    srv.server_close()


def test_europe_pmc_records_are_split_against_the_pubmed_search(server):
    status, html = call(server, "/run", {"strategy": TEXT, "known": "", "europepmc": "asthma"})
    assert status == 200 and "Europe PMC beside your PubMed search" in html
    assert "No PubMed ID (preprints and other material) (1)" in html
    assert "not retrieved by your PubMed search (1)" in html
    assert "Also retrieved by your PubMed search (1)" in html
    assert "<script>preprint" not in html


def test_no_words_means_europe_pmc_is_not_called(server):
    server.europepmc = lambda: None
    status, html = call(server, "/run", {"strategy": TEXT, "known": "", "europepmc": " "})
    assert status == 200 and "beside your PubMed search" not in html


def test_europe_pmc_failure_keeps_the_pubmed_results(server):
    server.europepmc = lambda: europepmc.EuropePMC(
        transport=lambda _: b"<html>", sleep=lambda _: None)
    _, html = call(server, "/run", {"strategy": TEXT, "known": "", "europepmc": "asthma"})
    assert "Europe PMC was not compared" in html and "Records found" in html


def test_scoreboard_page(server, tmp_path, monkeypatch):
    arm = {"found": 3, "share": 0.75, "median_records": 100}
    data = {"complete": False, "not_finished": 2, "run_at": "today", "totals": {
        "topics": 1, "included": 4,
        "arms": {name: dict(arm) for name in scoreboard_view.LABELS},
        "we_lose": [{"id": "<i>", "title": "t", "ours": 0, "best_other": 1, "included": 4,
                     "why": "refused"}]}}
    saved = tmp_path / "s.json"
    saved.write_text(json.dumps(data), encoding="utf-8")
    monkeypatch.setattr(web, "SCOREBOARD", saved)
    status, html = call(server, "/scoreboard")
    assert status == 200 and "3 of 4" in html and "width:75.0%" in html
    assert "Incomplete run" in html and "Where Synthesis Search loses (1)" in html
    assert "<i>" not in html and "What this cannot show" in html
    assert "<textarea" not in html


def test_scoreboard_page_without_a_file(server, tmp_path, monkeypatch):
    monkeypatch.setattr(web, "SCOREBOARD", tmp_path / "none.json")
    assert "No readable scoreboard yet" in call(server, "/scoreboard")[1]


def test_a_date_limit_is_applied_and_announced(server):
    sent = []

    def spy(params):
        sent.append(params["query"])
        return records(params)
    server.europepmc = lambda: europepmc.EuropePMC(transport=spy, sleep=lambda _: None)
    strategy = "\n".join([TEXT, "7. limit 6 to ed=19460101-20181119"])
    _, html = call(server, "/run", {"strategy": strategy, "known": "", "europepmc": "asthma"})
    assert sent == ["(asthma) AND (FIRST_PDATE:[1946-01-01 TO 2018-11-19])"]
    assert "Same dates as your strategy" in html


@pytest.mark.parametrize("lines,expected", [
    (["a.ti.", "limit 1 to yr=2000-2010"], ("2000/01/01", "2010/12/31")),
    (["a.ti.", "limit 1 to yr=2000-2010", "limit 2 to ed=20050101-20180101"],
     ("2005/01/01", "2010/12/31")),
    (["a.ti.", "limit 1 to yr=2000-2010", "1 or 2"], None),
    (["a.ti."], None),
])
def test_date_limit(lines, expected):
    assert xray.date_limit(ovid.parse(lines)) == expected


def test_coverage_is_shown_with_its_limits(server, tmp_path, monkeypatch):
    data = {"complete": True, "not_finished": 0, "run_at": "<b>", "totals": {
        "reviews": 2, "studies": 10, "rows_without_identifier": 3,
        "cells": {"both": 6, "only_pubmed": 1, "only_europepmc": 2, "neither": 1},
        "check": {"studies": 4, "pubmed": 3, "europepmc": 4}}}
    saved = tmp_path / "c.json"
    saved.write_text(json.dumps(data), encoding="utf-8")
    monkeypatch.setattr(web, "COVERAGE", saved)
    _, html = call(server, "/scoreboard")
    assert "2 (20.0%)" in html and "not only health" in html and "75.0% in PubMed" in html
    assert "<b><b>" not in html and "&lt;b&gt;" in html and "Health reviews only" not in html
    data["by_class"] = {"health": data["totals"], "not": {"reviews": 4},
                        "unclear": {"reviews": 1}}
    saved.write_text(json.dumps(data), encoding="utf-8")
    _, html = call(server, "/scoreboard")
    assert "Health reviews only" in html and "4 reviews classed" in html
    monkeypatch.setattr(web, "COVERAGE", tmp_path / "none.json")
    assert "Not measured yet" in call(server, "/scoreboard")[1]


def test_what_is_missing_is_shown_and_escaped(server, tmp_path, monkeypatch):
    summary = {"studies": 12, "present_after_all": 2, "still_not_found": 10,
               "no_crossref_record": 1, "types": [["journal-article", 9]],
               "journals": [["<i>Journal</i>", 4]]}
    saved = tmp_path / "g.json"
    saved.write_text(json.dumps({"summary": summary}), encoding="utf-8")
    monkeypatch.setattr(web, "GAPS", saved)
    _, html = call(server, "/scoreboard")
    assert "What is missing" in html and "Crossref type: journal-article" in html
    assert "<i>Journal" not in html and "&lt;i&gt;Journal" in html
    monkeypatch.setattr(web, "GAPS", tmp_path / "none.json")
    assert "What is missing" not in call(server, "/scoreboard")[1]
