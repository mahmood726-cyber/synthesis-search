"""X-ray tests against a tiny fake PubMed that evaluates real query syntax."""
import json
import re
import urllib.error

import pytest

from allsearch import eutils, report, xray

CORPUS = {  # pmid: set of "term[tag]" the record satisfies
    "1": {"asthma[ti]", "child[ti]"},
    "2": {"wheeze[ti]", "child[ti]"},
    "3": {"asthma[ti]"},                     # misses the child concept
    "4": {"asthma[ti]", "child[ti]", "mice[ti]"},  # removed by the exclusion
    "5": {"asthma[ti]", "child[ti]"},        # relevant to nobody
}


def evaluate(query):
    """Evaluate AND/OR/NOT queries over CORPUS using set arithmetic."""
    tokens = re.findall(r"\(|\)|AND|OR|NOT|[^\s()]+", query)
    position = 0

    def atom():
        nonlocal position
        token = tokens[position]
        position += 1
        if token == "(":
            value = chain()
            position += 1
            return value
        if token.endswith("[uid]"):
            return {token[:-5]} & set(CORPUS)
        return {p for p, terms in CORPUS.items() if token in terms}

    def chain():
        nonlocal position
        value = atom()
        while position < len(tokens) and tokens[position] in ("AND", "OR", "NOT"):
            op = tokens[position]
            position += 1
            other = atom()
            value = value & other if op == "AND" else value | other if op == "OR" else value - other
        return value

    return chain()


def fake(endpoint, params):
    if endpoint == "einfo.fcgi":
        return json.dumps({"einforesult": {"dbinfo": [
            {"dbbuild": "Build-1", "lastupdate": "2026/11/27 00:00"}]}}).encode()
    if endpoint == "esearch.fcgi":
        ids = sorted(evaluate(params["term"]))
        return json.dumps({"esearchresult": {
            "count": str(len(ids)), "idlist": ids[:params["retmax"]]}}).encode()
    articles = "".join(
        f"<PubmedArticle><MedlineCitation><PMID>{p}</PMID><Article>"
        f"<ArticleTitle>Study {p} &lt;script&gt;x&lt;/script&gt;</ArticleTitle></Article>"
        "<MeshHeadingList><MeshHeading><DescriptorName>Asthma</DescriptorName></MeshHeading>"
        "</MeshHeadingList></MedlineCitation></PubmedArticle>"
        for p in params["id"].split(","))
    return f"<PubmedArticleSet>{articles}</PubmedArticleSet>".encode()


STRATEGY = ["asthma.ti.", "wheeze.ti.", "1 or 2", "child.ti.", "mice.ti.", "(3 and 4) not 5"]
SEEDS = ["1", "2", "3", "4", "999"]


def client(**kwargs):
    return eutils.PubMed(transport=fake, sleep=lambda _: None, **kwargs)


def test_recall_and_miss_explanation():
    result = xray.xray(STRATEGY, SEEDS, client(), detail=True, title="t")
    assert result["status"] == "complete"
    assert result["records"] == 3                              # 1, 2, 5
    assert result["known"]["found"] == ["1", "2"]
    assert result["known"]["recall"] == 0.5
    assert result["known"]["not_in_pubmed"] == ["999"]
    blocked = {m["pmid"]: m["blocked_by"] for m in result["missed"]}
    assert blocked == {"3": [4], "4": [5]}


def test_operand_contributions():
    result = xray.xray(STRATEGY, SEEDS, client(), detail=True)
    block = next(b for b in result["blocks"] if b["line"] == 3)
    parts = {o["text"]: (o["records_only"], o["known_only"]) for o in block["operands"]}
    assert parts == {"asthma.ti.": (2, ["1"]), "wheeze.ti.": (1, ["2"])}


def test_budget_exhaustion_is_reported_not_hidden():
    result = xray.xray(STRATEGY, SEEDS, client(budget=5), detail=True)
    assert result["status"] == "partial" and "budget" in result["incomplete_reason"]
    assert result["requests"] <= 5
    assert "Incomplete report" in report.render(result)


def test_report_escapes_record_text():
    page = report.render(xray.xray(STRATEGY, SEEDS, client(), title="<img src=x>"))
    assert "<script>" not in page and "<img" not in page
    assert "&lt;script&gt;" in page and "Does not match line 4" in page


def test_no_seeds_means_no_recall_claim():
    result = xray.xray(STRATEGY, [], client())
    assert result["known"]["recall"] is None
    assert "no known studies" in report.render(result)


def test_non_numeric_seed_rejected():
    with pytest.raises(ValueError):
        xray.xray(STRATEGY, ["abc"], client())


@pytest.mark.parametrize("payload", [
    b"<html>busy</html>", b"{}", b'{"esearchresult": {"ERROR": "bad"}}',
    b'{"esearchresult": {"count": "x", "idlist": []}}'])
def test_bad_replies_fail_closed(payload):
    broken = eutils.PubMed(transport=lambda *_: payload, sleep=lambda _: None)
    with pytest.raises(eutils.PubMedError):
        broken.search("a")


def test_retries_then_gives_up():
    calls = []

    def busy(*_):
        calls.append(1)
        raise urllib.error.HTTPError("u", 429, "slow down", {}, None)

    with pytest.raises(eutils.PubMedError):
        eutils.PubMed(transport=busy, sleep=lambda _: None).search("a")
    assert len(calls) == 3


def test_inconsistent_id_check_fails_closed():
    def lying(*_):
        return b'{"esearchresult": {"count": "1", "idlist": ["77"]}}'

    with pytest.raises(eutils.PubMedError):
        eutils.PubMed(transport=lying, sleep=lambda _: None).matching(None, ["1"])


def test_ignored_phrases_are_recorded():
    def warned(*_):
        return json.dumps({"esearchresult": {
            "count": "0", "idlist": [],
            "errorlist": {"phrasesnotfound": ["zzz"]}}}).encode()

    c = eutils.PubMed(transport=warned, sleep=lambda _: None)
    c.search("zzz")
    assert ("phrasesnotfound", "zzz") in c.warnings


def test_unrecognised_terms_exclude_generated_spellings():
    warnings = [("quotedphrasesnotfound", '"Dental cavity liners"[mh:noexp]'),
                ("phrasesnotfound", "somatibation"), ("phrasesnotfound", "i"),
                ("outputmessages", "No items found."),
                ("quotedphrasesnotfound", '"Humans"[pa]')]
    assert xray.unrecognised(warnings, {"somatibation"}) == [
        '"Dental cavity liners"[mh:noexp]']
