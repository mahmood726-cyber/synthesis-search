"""The comparison sample must be fixed by its rule, not by the order of the input."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import openalex_sample as script  # noqa: E402


def topic(name, text):
    return {"id": name, "query_lines": [text]}


TOPICS = [topic(f"T{n}", f"word{n}.ti.") for n in range(30)]


def test_the_draw_does_not_depend_on_the_order_given():
    first = [t["id"] for t in script.strategies(TOPICS)]
    assert first == [t["id"] for t in script.strategies(list(reversed(TOPICS)))]
    assert len(first) == len(set(first)) == 20


def test_the_strategy_tried_by_hand_is_left_out():
    topics = TOPICS + [topic(script.TRIED, "other.ti.")]
    assert script.TRIED not in [t["id"] for t in script.strategies(topics, count=99)]


def test_identical_strategies_count_once():
    topics = [topic("A", "Asthma.ti."), topic("B", "asthma.ti.  ")]
    assert len(script.strategies(topics)) == 1


def test_records_are_a_fixed_hundred_or_all():
    ids = [str(n) for n in range(500)]
    drawn = script.records("T1", ids)
    assert len(drawn) == 100 and drawn == script.records("T1", reversed(ids))
    assert drawn != script.records("T2", ids)
    assert sorted(script.records("T1", ["2", "1", "1"])) == ["1", "2"]


def test_a_pass_needs_all_three_conditions():
    import openalex_ours as ours
    assert ours.passes({"share": 0.99, "widening": 2.0})
    assert not ours.passes({"share": 0.989, "widening": 1.0})
    assert not ours.passes({"share": 1.0, "widening": 2.01})
    assert not ours.passes({"share": 1.0, "widening": None})
    assert not ours.passes({})


def test_a_saved_measurement_counts_only_for_the_identical_query():
    import openalex_ours as ours
    from allsearch import stats
    saved = {"status": "run", "query_sha256": stats.digest(["a[ti]"])}
    assert ours.applies(saved, "a[ti]")
    assert not ours.applies(saved, "b[ti]")
    assert not ours.applies({"status": "not translated"}, "a[ti]")
    assert not ours.applies(None, "a[ti]")
