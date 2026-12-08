"""Europe PMC connector and scoreboard, without the network."""
import json
import re
import sys
import urllib.error
from pathlib import Path

import pytest

from allsearch import eutils, europepmc

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import scoreboard  # noqa: E402
from test_xray import fake as pubmed_fake  # noqa: E402

HELD = {"1", "2", "3"}
TITLE_HITS = {"2"}


def reply(ids, total=None):
    return json.dumps({"hitCount": len(ids) if total is None else total, "resultList": {
        "result": [{"id": p, "source": "MED", "pmid": p, "title": f"T{p}"} for p in ids]}}).encode()


def epmc_fake(params):
    asked = re.findall(r"EXT_ID:(\d+)", params["query"])
    if not asked:
        return reply(sorted(TITLE_HITS)[:params["pageSize"]], total=len(TITLE_HITS))
    pool = TITLE_HITS if params["query"].startswith("(") else HELD
    return reply([p for p in asked if p in pool])


def epmc(transport=epmc_fake):
    return europepmc.EuropePMC(transport=transport, sleep=lambda _: None)


def test_europe_pmc_search_and_matching():
    assert epmc().search("asthma", size=1)["total"] == 1
    assert epmc().matching(None, ["1", "9"]) == {"1"}
    assert epmc().matching("asthma", ["1", "2"]) == {"2"}


@pytest.mark.parametrize("payload", [
    b"<html>busy</html>", b"{}", reply(["1"], total=50), b'{"hitCount": "x"}'])
def test_europe_pmc_fails_closed(payload):
    with pytest.raises(europepmc.EuropePMCError):
        epmc(lambda _: payload).search("a", size=10)


def test_europe_pmc_retries_a_busy_server_only():
    for code, expected in ((400, 1), (500, 3)):
        calls = []

        def broken(_, code=code):
            calls.append(1)
            raise urllib.error.HTTPError("u", code, "no", {}, None)
        with pytest.raises(europepmc.EuropePMCError):
            epmc(broken).search("a")
        assert len(calls) == expected


def test_title_words_follow_the_fixed_rule():
    assert scoreboard.title_query("Vaccines for preventing typhoid fever") == \
        "vaccines AND preventing AND typhoid AND fever"
    with pytest.raises(ValueError):
        scoreboard.title_query("of the")


def topic(name, lines, included):
    return {"id": name, "title": "asthma child", "query_lines": lines,
            "included": included, "original_result_count": 5}


def pubmed():
    return eutils.PubMed(transport=pubmed_fake, sleep=lambda _: None)


def test_arms_are_scored_and_a_refusal_counts_as_zero(tmp_path):
    topics = [topic("A", ["asthma.ti."], ["1", "2", "999"]), topic("B", ["x.in."], ["2"])]
    result = scoreboard.run(topics, pubmed(), epmc(), tmp_path / "s.json")
    assert result["complete"]
    first, second = result["topics"]
    assert first["included"] == 2                          # 999 is not in PubMed
    assert first["arms"]["translation"]["found"] == ["1"]
    assert first["arms"]["europepmc_title"]["found"] == ["2"]
    assert second["arms"]["translation"]["status"] == "refused"
    arm = result["totals"]["arms"]["translation"]
    assert (arm["found"], result["totals"]["included"], arm["searched"]) == (1, 3, 1)
    assert [x["id"] for x in result["totals"]["we_lose"]] == ["A", "B"]
    page = scoreboard.markdown(result)
    assert "Where Synthesis Search loses" in page and "What this cannot show" in page


def test_finished_topics_are_reused_and_a_short_budget_is_reported(tmp_path):
    topics = [topic("A", ["asthma.ti."], ["1"])]
    out = tmp_path / "s.json"
    scoreboard.run(topics, pubmed(), epmc(), out)
    again, other = pubmed(), epmc()
    scoreboard.run(topics, again, other, out)
    assert again.used == 0 and other.used == 0
    short = eutils.PubMed(transport=pubmed_fake, sleep=lambda _: None, budget=1)
    result = scoreboard.run(topics, short, epmc(), tmp_path / "t.json")
    assert not result["complete"] and result["stopped"]
