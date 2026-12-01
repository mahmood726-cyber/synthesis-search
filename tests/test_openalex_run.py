"""The OpenAlex counts must follow the protocol and fail closed."""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import openalex_form as form  # noqa: E402
import openalex_run as run  # noqa: E402

BASE = {"get_rows": "works", "filter_rows": [{"column_id": "x", "value": "asthma"}]}


class Fake:
    """Returns the asked PubMed IDs that are in `hits`; counts 50 for anything else."""

    def __init__(self, hits=(), valid=True, meta=None):
        self.hits, self.valid, self.meta, self.sent = set(hits), valid, meta or {}, []

    def __call__(self, url, payload):
        self.sent.append((url, payload))
        if url.endswith("/query"):
            body = {"validation": {"valid": self.valid}, "oqo": BASE}
        else:
            asked = [f["value"] for row in payload["oqo"]["filter_rows"]
                     for f in row.get("filters", [])]
            got = [p for p in asked if p in self.hits]
            body = {"meta": dict({"count": len(got) if asked else 50}, **self.meta),
                    "results": [{"ids": {"pmid": run.PMID_URL + p}} for p in got]}
        return 200, json.dumps(body).encode()


ROW = {"id": "T1", "sample": ["1", "2", "3"], "included": ["1"], "original": 3,
       "lines": ["asthma.ti."]}
OK = {"status": "translated", "oql": "get works"}


def test_a_condition_is_added_without_changing_the_query():
    more = run.narrowed(BASE, {"column_id": "y"})
    assert more["filter_rows"] == BASE["filter_rows"] + [{"column_id": "y"}]
    assert len(BASE["filter_rows"]) == 1


def test_identifiers_are_asked_a_hundred_at_a_time():
    ids = [str(n) for n in range(1, 251)]
    fake = Fake(hits=ids)
    assert run.Client(fake).which(BASE, ids) == set(ids)
    assert len(fake.sent) == 3


def test_a_strategy_is_measured_and_judged():
    got = run.measure(ROW, OK, run.Client(Fake(hits={"1", "2", "3"})), 30, "2018/03/09")
    assert got["retrieved"] == 3 and got["included_found"] == 1
    assert got["year_to"] == 2017 and got["widening"] == 50 / 30 and got["passes"]
    lost = run.measure(ROW, OK, run.Client(Fake(hits={"1", "2"})), 30, "2018/03/09")
    assert not lost["passes"]
    broad = run.measure(ROW, OK, run.Client(Fake(hits={"1", "2", "3"})), 20, "2018/03/09")
    assert not broad["passes"]


def test_an_error_on_the_website_fails_without_any_request():
    fake = Fake()
    got = run.measure(ROW, {"status": "error", "message": "no"}, run.Client(fake), 3, "2018")
    assert got["passes"] is False and not fake.sent


def test_a_query_openalex_rejects_is_unmeasured_not_failed():
    got = run.measure(ROW, OK, run.Client(Fake(valid=False)), 3, "2018/01/01")
    assert "unmeasured" in got and "passes" not in got


@pytest.mark.parametrize("retrieved, passes, undecided", [
    (95, False, False), (96, True, True), (99, True, True), (100, True, False)])
def test_the_share_rule_for_a_sample(retrieved, passes, undecided):
    assert run.share_passes(retrieved, 100, 500) == (passes, undecided)


def test_the_share_is_exact_when_every_record_is_sampled():
    assert run.share_passes(42, 43, 43) == (False, False)
    assert run.share_passes(43, 43, 43) == (True, False)


def test_no_decision_until_all_are_measured():
    some = [{"passes": True}] * 19 + [{"unmeasured": "x"}]
    assert run.decision(some, 12).startswith("none")
    assert "stops" in run.decision([{"passes": True}] * 12 + [{"passes": False}] * 8, 12)
    assert "unchanged" in run.decision([{"passes": True}] * 11 + [{"passes": False}] * 9, 12)


@pytest.mark.parametrize("status, body", [
    (429, b'{"error": "limit"}'), (200, b"<html>"), (200, b'{"meta": {}}'),
    (200, b'{"meta": {"count": 1, "timed_out": true}}')])
def test_a_bad_reply_stops_the_run(status, body):
    with pytest.raises(run.Stop):
        run.Client(lambda *a: (status, body)).count(BASE)


def test_a_record_not_asked_for_stops_the_run():
    body = json.dumps({"meta": {"count": 1},
                       "results": [{"ids": {"pmid": run.PMID_URL + "9"}}]}).encode()
    with pytest.raises(run.Stop):
        run.Client(lambda *a: (200, body)).which(BASE, ["1"])


def test_a_reply_is_asked_for_once():
    fake = Fake()
    client = run.Client(fake)
    assert client.count(BASE) == client.count(BASE) == 50 and len(fake.sent) == 1


def test_a_timed_out_search_is_asked_again():
    replies = [b'{"meta": {"count": 1, "timed_out": true}}', b'{"meta": {"count": 7}}']
    client = run.Client(lambda *a: (200, replies.pop(0)))
    assert client.count(BASE) == 7 and client.used == 2


def test_a_search_date_is_asked_for_only_once():
    cache = {"date T1": [30, "2018/03/09"]}  # no PubMed request may be needed
    assert run.dates([ROW | {"set": "dev"}], {"strategies": []}, cache, None) == {
        "T1": (30, "2018/03/09")}


def test_strategies_are_numbered_once():
    assert form.numbered(["asthma.ti.", "1 or 1"]) == "1. asthma.ti.\n2. 1 or 1"
    assert form.numbered(["1. asthma.ti.", "2. 1 or 1"]) == "1. asthma.ti.\n2. 1 or 1"


def test_a_strategy_cannot_break_out_of_the_page():
    html = form.page([{"id": "T1", "lines": ["</script><b>"]}])
    assert "</script><b>" not in html and html.count("</script>") == 2


def test_a_query_pasted_for_another_strategy_is_unmeasured_not_scored():
    other = {"status": "translated", "oql": "get works where title-abstract has (glaucoma OR cataract)"}
    got = run.measure(ROW, other, run.Client(Fake()), 3, "2018/01/01")
    assert "does not resemble" in got["unmeasured"]
    own = {"status": "translated", "oql": "get works where title has asthma"}
    assert run.plausible(ROW["lines"], own["oql"])


def test_a_query_made_for_another_text_is_refused_when_its_hash_is_known():
    from allsearch import stats
    pasted = dict(OK, strategy_sha256=stats.digest(["something else"]))
    assert "another text" in run.measure(ROW, pasted, run.Client(Fake()), 3, "2018/01/01")["unmeasured"]


def test_the_days_a_count_was_taken_are_recorded():
    got = run.measure(ROW, OK, run.Client(Fake(hits={"1", "2", "3"})), 30, "2018/03/09")
    assert got["counted_on"] and got["share_ok"] is True
