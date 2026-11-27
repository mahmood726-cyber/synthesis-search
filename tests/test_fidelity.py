"""Retrieval check, off-peak guard and wildcard spellings, without the network."""
import datetime as dt
import json
import re
import sys
from pathlib import Path

import pytest

from allsearch import eutils, fidelity, pubmed

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import fidelity as script  # noqa: E402  (scripts/fidelity.py)

# PMID: terms the record satisfies. "9" has left PubMed.
CORPUS = {"1": {"asthma[ti]", "child[ti]"}, "2": {"asthma[ti]"},
          "3": {"asthma[ti]", "child[ti]", "mice[ti]"}, "4": {"asthma[ti]", "child[ti]"},
          "5": {"asthma[ti]", "child[ti]"}}
LATE = {"5"}  # entered PubMed after the original search
STRATEGY = ["asthma.ti.", "child.ti.", "mice.ti.", "(1 and 2) not 3"]


def evaluate(query):
    capped = re.search(r' AND \("1800/01/01"\[edat\] : "[\d/]+"\[edat\]\)$', query)
    if capped:
        return evaluate(query[:capped.start()]) - LATE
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
    if endpoint == "esearch.fcgi":
        ids = sorted(evaluate(params["term"]))
        return json.dumps({"esearchresult": {
            "count": str(len(ids)), "idlist": ids[:params["retmax"]]}}).encode()
    return (f"<PubmedArticleSet><PubmedArticle><MedlineCitation><PMID>{params['id']}</PMID>"
            "</MedlineCitation><PubmedData><History><PubMedPubDate PubStatus='entrez'>"
            "<Year>2018</Year><Month>3</Month><Day>7</Day></PubMedPubDate></History>"
            "</PubmedData></PubmedArticle></PubmedArticleSet>").encode()


def client(**kwargs):
    return eutils.PubMed(transport=fake, sleep=lambda _: None, **kwargs)


def test_measure_counts_losses_and_traces_them():
    result = fidelity.measure(STRATEGY, ["1", "2", "3", "4", "9"], client(),
                              included=["1", "2", "9"])
    assert result["records"] == 3                      # 1, 4, 5
    assert result["records_to_cutoff"] == 2            # 5 came later
    assert result["cutoff"] == "2018/03/07"
    assert result["original"] == 5 and result["no_longer_in_pubmed"] == 1
    assert result["retrieved"] == 2 and result["share"] == 0.5
    assert result["widening"] == 0.5
    assert result["lost"] == ["2", "3"]
    blocked = {b["line"]: (b["wanted"], b["pmids"]) for b in result["blocked_by"]}
    assert blocked == {2: (True, ["2"]), 3: (False, ["3"])}
    assert result["unexplained"] == []
    assert (result["included_found"], result["included"]) == (1, 2)


def test_measure_checks_in_chunks_when_the_result_is_too_long(monkeypatch):
    monkeypatch.setattr(fidelity.xray, "LIST_LIMIT", 1)
    result = fidelity.measure(STRATEGY, ["1", "2", "4"], client())
    assert result["retrieved"] == 2 and result["lost"] == ["2"]


@pytest.mark.parametrize("original,included", [([], []), (["1"], ["2"])])
def test_measure_fails_closed(original, included):
    with pytest.raises(ValueError):
        fidelity.measure(STRATEGY, original, client(), included=included)


def test_script_saves_and_resumes(tmp_path):
    data = {"commit": "c", "split": "s", "topics": [
        {"id": "A", "title": "a", "query_lines": STRATEGY, "included": ["1"],
         "original_result_count": 3},
        {"id": "B", "title": "b", "query_lines": ["1 or 1"], "included": [],
         "original_result_count": 1}]}
    originals = {"A": ["1", "2", "4"], "B": ["1"]}
    out = tmp_path / "f.json"
    first = client()
    summary = script.run(data, originals, first, out)
    assert summary["measured"] == 1 and summary["not_translated"] == 1
    assert summary["not_finished"] == 0 and first.used > 0
    again = client()
    script.run(data, originals, again, out)
    assert again.used == 0                              # nothing changed, nothing asked
    stopped = script.run(data, originals, client(budget=1), tmp_path / "g.json")
    assert stopped["not_finished"] == 1 and stopped["stopped"]


def test_resume_keeps_later_finished_topics_and_redoes_changed_ones(tmp_path):
    def topic(name, lines):
        return {"id": name, "title": name, "query_lines": lines, "included": [],
                "original_result_count": 1}
    data = {"commit": "c", "split": "s",
            "topics": [topic("A", ["asthma.ti."]), topic("B", ["child.ti."])]}
    originals = {"A": ["1"], "B": ["1"]}
    out = tmp_path / "f.json"
    script.run(data, originals, client(), out)
    data["topics"][0]["query_lines"] = ["mice.ti."]     # A must be measured again
    summary = script.run(data, originals, client(budget=0), out)
    saved = json.loads(out.read_text(encoding="utf-8"))
    assert [row["id"] for row in saved["topics"]] == ["B"]
    assert saved["stopped"] and summary["not_finished"] == 1


def test_script_rejects_a_wrong_result_set(tmp_path):
    data = {"commit": "c", "split": "s", "topics": [
        {"id": "A", "title": "a", "query_lines": STRATEGY, "included": [],
         "original_result_count": 2}]}
    with pytest.raises(ValueError):
        script.run(data, {"A": ["1"]}, client(), tmp_path / "f.json")


def at(text):
    return dt.datetime.fromisoformat(text).replace(tzinfo=dt.timezone.utc)


@pytest.mark.parametrize("utc,expected", [
    ("2026-11-27T21:58", False),   # Friday 16:58 Eastern standard
    ("2026-11-28T01:59", False),   # Friday 20:59
    ("2026-11-28T02:00", True),    # Friday 21:00
    ("2026-11-28T15:00", True),    # Saturday
    ("2026-11-30T04:59", True),    # Sunday 23:59
    ("2026-11-30T09:59", True),    # Monday 04:59
    ("2026-11-30T10:00", False),   # Monday 05:00
    ("2026-07-06T09:00", False),   # Monday 05:00 daylight time
    ("2026-07-06T08:59", True),    # Monday 04:59 daylight time
    ("2026-07-07T01:00", True),    # Monday 21:00 daylight time
])
def test_off_peak(utc, expected):
    assert eutils.off_peak(at(utc)) is expected


def test_large_jobs_are_refused_at_peak_times():
    peak, quiet = (lambda: at("2026-11-27T15:00")), (lambda: at("2026-11-28T15:00"))
    with pytest.raises(eutils.PubMedError):
        client(budget=101, polite=True, clock=peak)
    client(budget=100, polite=True, clock=peak)
    client(budget=500, polite=True, clock=quiet)
    with pytest.raises(eutils.PubMedError):             # the real client is polite by default
        eutils.PubMed(budget=101, clock=peak)


def test_large_job_stops_when_off_peak_ends():
    moments = [at("2026-11-30T09:59")]
    long = client(budget=300, polite=True, clock=lambda: moments[0])
    for _ in range(100):
        long.search("asthma[ti]")
    moments[0] = at("2026-11-30T10:00")
    with pytest.raises(eutils.BudgetExhausted):
        long.search("asthma[ti]")


def test_entry_date_for_another_record_is_an_error():
    def other(endpoint, params):
        return fake(endpoint, dict(params, id="2"))
    with pytest.raises(eutils.PubMedError):
        eutils.PubMed(transport=other, sleep=lambda _: None).entry_date("1")


def test_two_wildcards_are_spelled_out():
    query, notes = pubmed.translate(["s?nc?umar.ti."])
    for word in ("sincumar[ti]", "syncumar[ti]", "sncumar[ti]"):
        assert word in query
    assert query.count("[ti]") <= pubmed.MAX_VARIANTS
    assert any("spelled out" in n.text for n in notes)


def test_too_many_wildcards_still_fail():
    with pytest.raises(pubmed.Untranslatable):
        pubmed.translate(["a?b?c?d.ti."])


def test_wildcard_inside_a_word():
    query, notes = pubmed.translate(["ND*YAG.ti."])
    assert query == "(NDYAG[ti] OR (ND[ti] AND YAG[ti]))"
    assert any(n.effect == "may differ" for n in notes)


def test_wildcard_inside_an_excluded_word_is_never_excluded():
    query, _ = pubmed.translate(["laser.ti.", "ND*YAG.ti.", "1 not 2"])
    assert "YAG" not in query
