import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import benchmark  # noqa: E402

TOPIC = "Topic: CD1 \n\nTitle: A title \n\nQuery: \nexp X/\n1 or 1\n\nPids: \n    11 \n    12 \n"


def test_parse_topic():
    topic = benchmark.parse_topic(TOPIC)
    assert topic == {"id": "CD1", "title": "A title",
                     "query_lines": ["exp X/", "1 or 1"], "pids": ["11", "12"]}


@pytest.mark.parametrize("text", ["", TOPIC.replace("Pids:", ""), TOPIC.replace("12", "x1"),
                                  TOPIC.replace("exp X/\n1 or 1\n", "")])
def test_bad_topic_fails_closed(text):
    with pytest.raises(ValueError):
        benchmark.parse_topic(text)


def test_parse_qrels_keeps_topics_with_no_positives():
    text = "CD1     0  11     1  \nCD1 0 12 0\nCD2 0 13 0\n"
    assert benchmark.parse_qrels(text) == {"CD1": {"11"}, "CD2": set()}


@pytest.mark.parametrize("line", ["CD1 0 11", "CD1 0 abc 1", "CD1 0 11 2"])
def test_bad_qrels_fails_closed(line):
    with pytest.raises(ValueError):
        benchmark.parse_qrels(line)


def test_score():
    result = benchmark.score([1, 2, 2, 9], ["1", "3"])
    assert result == {"gold": 2, "found": 1, "missed": ["3"], "recall": 0.5,
                      "retrieved": 3, "needed_to_read": 3.0}


def test_score_nothing_found():
    result = benchmark.score([], ["1"])
    assert result["recall"] == 0 and result["needed_to_read"] is None


def test_score_empty_gold_is_an_error():
    with pytest.raises(ValueError):
        benchmark.score(["1"], [])


def test_frozen_benchmark():
    data = json.loads(benchmark.FROZEN.read_text(encoding="utf-8"))
    assert data["role"] == "development" and "Training" in data["split"]
    topics = data["topics"]
    assert len(topics) == 20
    assert sum(bool(t["included"]) for t in topics) == 19
    assert sum(len(t["included"]) for t in topics) == 286
    assert sum(len(t["screened_in"]) for t in topics) == 448
    assert len({t["id"] for t in topics}) == 20
