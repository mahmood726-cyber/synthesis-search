"""The look at studies in neither source, without the network."""
import json
import sys
import urllib.error
from pathlib import Path

import pytest

from allsearch import eutils, europepmc

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import gaps  # noqa: E402

TITLE = "Étude of a <i>long</i> and distinctive title &amp; more"


@pytest.mark.parametrize("title,year,expected", [
    ("Etude of a long and distinctive title & more.", 2001, True),
    ("ETUDE OF A LONG AND DISTINCTIVE TITLE AND MORE", 2001, False),
    ("Etude of a long and distinctive title & more", 2003, False),
    ("Etude of a long and distinctive title & more", "", True),
])
def test_same_study_needs_the_same_title_and_a_close_year(title, year, expected):
    assert gaps.same_study(TITLE, 2000, title, year) is expected


def test_short_titles_never_match():
    assert not gaps.same_study("Editorial", 2000, "Editorial", 2000)


def reply(**work):
    base = {"title": [TITLE], "type": "journal-article", "container-title": ["J"],
            "issued": {"date-parts": [[2000, 1]]}}
    return json.dumps({"message": dict(base, **work)}).encode()


def test_crossref_reads_a_work_and_reports_an_unknown_doi():
    work = gaps.crossref("10.1/x", transport=lambda _: reply(), sleep=lambda _: None)
    assert (work["year"], work["journal"], work["language"]) == (2000, "J", "")

    def unknown(url):
        raise urllib.error.HTTPError(url, 404, "no", {}, None)
    assert gaps.crossref("10.1/x", transport=unknown, sleep=lambda _: None) is None


@pytest.mark.parametrize("transport", [
    lambda _: b"<html>", lambda _: b"{}",
    lambda url: (_ for _ in ()).throw(urllib.error.HTTPError(url, 400, "no", {}, None)),
    lambda url: (_ for _ in ()).throw(OSError("down"))])
def test_crossref_fails_closed(transport):
    with pytest.raises(gaps.CrossrefError):
        gaps.crossref("10.1/x", transport=transport, sleep=lambda _: None)


def test_title_searches_keep_only_the_same_study():
    def pubmed(endpoint, params):
        if endpoint == "esearch.fcgi":
            assert "distinctive[ti]" in params["term"] and "<i>" not in params["term"]
            return json.dumps({"esearchresult": {"count": "2", "idlist": ["1", "2"]}}).encode()
        return ("<PubmedArticleSet>" + "".join(
            f"<PubmedArticle><MedlineCitation><PMID>{p}</PMID><Article><ArticleTitle>{t}"
            "</ArticleTitle></Article></MedlineCitation></PubmedArticle>"
            for p, t in (("1", "Etude of a long and distinctive title &amp; more."),
                         ("2", "Another paper"))) + "</PubmedArticleSet>").encode()

    def other(_):
        return json.dumps({"hitCount": 1, "resultList": {"result": [
            {"id": "9", "source": "AGR", "title": TITLE, "pubYear": "2001"}]}}).encode()

    client = eutils.PubMed(transport=pubmed, sleep=lambda _: None)
    epmc = europepmc.EuropePMC(transport=other, sleep=lambda _: None)
    row = gaps.describe_one("", "10.1/x", client, epmc, lambda _: {
        "title": TITLE, "year": 2000, "type": "", "journal": "", "language": ""})
    assert row["pubmed_by_title"] == ["1"] and row["europepmc_by_title"] == ["AGR:9"]


def test_summary_counts_each_study_once_and_describes_only_the_unfound():
    work = {"title": "x" * 40, "year": 1995, "type": "journal-article", "journal": "J",
            "language": "de"}

    def row(doi, crossref, pubmed=(), epmc=(), review="R"):
        return {"pmid": "", "doi": doi, "crossref": crossref, "pubmed_by_title": list(pubmed),
                "europepmc_by_title": list(epmc), "review": review}

    rows = [row("a", work, pubmed=["1"]), row("b", work, epmc=["AGR:1"]),
            row("c", work), row("c", work, review="S"), row("d", None)]
    s = gaps.summarise(rows)
    assert (s["instances"], s["studies"], s["present_after_all"], s["still_not_found"]) == \
        (5, 4, 2, 2)
    assert (s["in_pubmed_by_title"], s["only_europepmc_by_title"]) == (1, 1)
    assert s["no_crossref_record"] == 1 and s["languages"] == [("de", 1)]
    assert "Present after all" in gaps.markdown({"run_at": "now", "summary": s})
