import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import seeded  # noqa: E402
from allsearch import eutils, ovid  # noqa: E402

STRATEGY = [
    "exp Asthma/",
    "(asthma* or wheezing).ti,ab.",
    "bronchial spasm.tw.",
    "or/1-3",
    "exp Steroids/",
    "4 and 5",
]


def changed(kind, raw=STRATEGY):
    planted = seeded.plant("T1", raw, kind)
    assert planted, kind
    return planted[0][planted[1] - 1], planted[1]


def test_every_kind_finds_a_place_and_changes_the_parsed_strategy():
    for kind in seeded.KINDS:
        text, number = changed(kind)
        assert ovid.parse_line(text, number).node != ovid.parse_line(STRATEGY[number - 1], number).node, kind


def test_planting_is_repeatable():
    for kind in seeded.KINDS:
        assert seeded.plant("T1", STRATEGY, kind) == seeded.plant("T1", STRATEGY, kind)


def test_the_changes_are_what_the_protocol_says():
    assert changed("or_to_and") == ("and/1-3", 4)
    assert changed("and_to_or") == ("4 or 5", 6)
    assert changed("title_only")[0].endswith(".ti.")
    assert changed("truncation_dropped") == ("(asthma or wheezing).ti,ab.", 2)
    assert changed("term_left_out")[0] in ("(asthma*).ti,ab.", "(wheezing).ti,ab.")
    assert changed("explode_dropped")[0] in ("Asthma/", "Steroids/")


def test_excluded_lines_are_left_alone():
    raw = ["asthma.ti.", "exp Animals/", "1 not 2"]
    assert seeded.plant("T1", raw, "explode_dropped") is None


def test_left_out_and_repeated_are_noticed_without_searching():
    raw = STRATEGY
    for kind in ("line_left_out", "term_repeated"):
        lines, _ = seeded.plant("T1", raw, kind)
        assert seeded.static(raw, lines) == "warned", kind
    lines, _ = seeded.plant("T1", raw, "truncation_dropped")
    assert seeded.static(raw, lines) == "silent"


def test_chance_of_a_known_study_going_missing():
    assert seeded.chance(10, 0, 5) == 0.0
    assert seeded.chance(10, 10, 1) == 1.0
    assert seeded.chance(10, 1, 5) == 0.5
    assert seeded.chance(3, 1, 10) == 1.0


def test_measuring_compares_with_the_unchanged_search():
    def transport(endpoint, params):
        term = params["term"]
        if params["db"] != "pubmed":
            return json.dumps({"esearchresult": {"count": "0", "idlist": []}}).encode()
        wanted = [p for p in ("1", "2") if f"{p}[uid]" in term]
        if wanted and "Title]" not in term and "[ti]" not in term:
            ids = wanted
        else:
            ids = wanted[:1]
        return json.dumps({"esearchresult": {"count": str(len(ids) if wanted else 7),
                                             "idlist": ids}}).encode()

    client = seeded.Cached(transport=transport, sleep=lambda s: None)
    item = {"id": "T1", "query_lines": ["asthma.ti,ab."], "included": ["1", "2"]}
    rows = [{"id": "T1", "kind": "title_only", "line": 1, "after": "asthma.ti.", "static": "silent"}]
    result = seeded.measure_topic(client, item, rows)[0]
    assert (result["n"], result["lost"]) == (2, 1)
    summary = seeded.summarise([result])["title_only"]
    assert summary["harmful"] == 1 and summary["caught_by_all_known"] == 1.0


def test_identical_requests_are_sent_once():
    calls = []

    def transport(endpoint, params):
        calls.append(params["term"])
        return json.dumps({"esearchresult": {"count": "0", "idlist": []}}).encode()

    client = seeded.Cached(transport=transport, sleep=lambda s: None)
    client.search("a")
    client.search("a")
    assert calls == ["a"] and client.used == 1
    assert isinstance(client, eutils.PubMed)
