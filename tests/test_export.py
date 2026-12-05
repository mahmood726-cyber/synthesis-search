"""Saving records for screening software: all of them, or none."""
import json
import sys
from pathlib import Path

import pytest

from allsearch import __main__ as cli
from allsearch import eutils, export, scoreboard_view, web

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "tests")]
import heldout  # noqa: E402
from test_ui import call, server  # noqa: E402,F401  (pytest fixture)

STRATEGY = ["asthma.ti.", "wheeze.ti.", "1 or 2"]


def record(pmid):
    return f"PMID- {pmid}\r\nTI  - Study {pmid}\r\nAB  - Mentions PMID- 999 mid line.\r\n"


def pubmed(count=3, sent=None, drop=()):
    """A PubMed holding `count` matches; `drop` are records it fails to send."""
    ids = [str(n) for n in range(1, (count if sent is None else sent) + 1)]

    def transport(endpoint, params):
        if endpoint == "esearch.fcgi":
            if params.get("db") == "mesh":
                return b'{"esearchresult": {"idlist": []}}'
            listed = ids[:int(params["retmax"])]
            return json.dumps({"esearchresult": {"count": str(count),
                                                 "idlist": listed}}).encode()
        assert params["rettype"] == "medline" and params["retmode"] == "text"
        return ("\r\n" + "\r\n".join(record(p) for p in params["id"].split(",")
                                     if p not in drop)).encode()
    return eutils.PubMed(transport=transport, sleep=lambda _: None)


def test_every_record_is_saved_in_pubmeds_own_format():
    text, count = export.export(pubmed(450), STRATEGY)
    assert count == 450 and "\r" not in text
    assert [b.split("\n")[0] for b in text.strip().split("\n\n")] == \
        [f"PMID- {n}" for n in range(1, 451)]


def test_ids_only():
    assert export.export(pubmed(), STRATEGY, "pmids") == ("1\n2\n3\n", 3)


@pytest.mark.parametrize("client,message", [
    (lambda: pubmed(10_001, sent=3), "at most 10,000"),
    (lambda: pubmed(0), "no records"),
    (lambda: pubmed(5, sent=4), "listed 4")])
def test_an_incomplete_list_saves_nothing(client, message):
    with pytest.raises(export.ExportError, match=message):
        export.export(client(), STRATEGY)


def test_a_record_pubmed_does_not_send_saves_nothing():
    with pytest.raises(eutils.PubMedError, match="1 missing"):
        export.export(pubmed(3, drop=("2",)), STRATEGY)


def test_an_unknown_format_is_refused():
    with pytest.raises(export.ExportError):
        export.export(pubmed(), STRATEGY, "../x")


def test_the_page_sends_a_named_file(server):
    server.client = lambda: pubmed()
    typed = "1 asthma.ti.\r\n2 wheeze.ti.\r\n3 1 or 2"
    status, body = call(server, "/export", {"strategy": typed, "format": "nbib"})
    assert status == 200 and body.startswith("PMID- 1") and "<html" not in body


def test_the_download_is_offered_only_when_it_can_be_complete():
    card = web.download_card('</textarea><script>x</script>', 12)
    assert "action='/export'" in card and "<script>" not in card
    assert "<form" not in web.download_card("a", 10_001)
    assert web.download_card("a", 0) == ""


def test_a_failed_download_shows_why_and_sends_no_file(server):
    server.client = lambda: pubmed(3, drop=("2",))
    status, body = call(server, "/export", {"strategy": "asthma.ti.", "format": "nbib"})
    assert "nothing was saved" in body and "<html" in body
    assert server.busy.acquire(blocking=False)
    server.busy.release()


def test_a_refused_strategy_is_not_exported(server):
    server.client = lambda: pytest.fail("PubMed must not be called")
    status, body = call(server, "/export", {"strategy": "heparin.in.", "format": "nbib"})
    assert "cannot be searched" in body


def test_another_site_cannot_start_a_download(server):
    server.client = lambda: pytest.fail("PubMed must not be called")
    status, _ = call(server, "/export", {"strategy": "asthma.ti.", "format": "nbib"},
                     headers={"Origin": "http://elsewhere.example"})
    assert status == 403


def test_the_command_line_will_not_overwrite_a_file(tmp_path, monkeypatch, capsys):
    strategy = tmp_path / "s.txt"
    strategy.write_text("\n".join(STRATEGY), encoding="utf-8")
    out = tmp_path / "records.nbib"
    fake = pubmed()  # made before the class is replaced
    monkeypatch.setattr(eutils, "PubMed", lambda budget: fake)
    args = ["export", "--strategy", str(strategy), "--out", str(out)]
    assert cli.main(args) == 0 and out.read_text(encoding="utf-8").startswith("PMID- 1")
    out.write_text("keep me", encoding="utf-8")
    assert cli.main(args) == 2 and out.read_text(encoding="utf-8") == "keep me"


def test_the_results_page_offers_the_download(server):
    status, html = call(server, "/run", {"strategy": "asthma.ti.", "known": ""})
    assert status == 200 and "action='/export'" in html
    assert html.index("Records to screen") < html.index("action='/export'")


# ---- the scoreboard page -------------------------------------------------

def test_the_page_pass_mark_is_the_agreed_one():
    assert scoreboard_view.PASS == heldout.PASS_MARK


def test_the_scoreboard_page_shows_all_three_held_back_tests_and_the_reference():
    html = scoreboard_view.render(ROOT / "reports" / "scoreboard.json")
    assert html.index("Tests on held-back strategies") < html.index("corrected on")
    assert html.count("<b>Fell short</b>") == 2 and html.count("<b>Passed</b>") == 1
    assert "10 of 18" in html and "24 of 32" in html
    assert "had been seen before the run" in html and "gave no refusal" in html
    assert "found all, by construction" in html


@pytest.mark.parametrize("share,shown", [
    (1, "100%"), (0.99983, "99.98%"), (0.999999, "99.99%"), (0.1372, "13.72%"), (0, "0.00%")])
def test_a_share_short_of_everything_never_reads_as_all(share, shown):
    assert scoreboard_view.percent(share) == shown


def test_a_missing_test_result_is_said_not_hidden(tmp_path):
    html = scoreboard_view.render(tmp_path / "scoreboard.json")
    assert html.count("Result could not be read") == 3
