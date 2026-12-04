"""Notes for rules that widen or narrow a line must not be filed as the usual PubMed difference (review 2026-12-04)."""
from allsearch import web


def notes(line):
    return web.translation([line])[0]["notes"]


def texts(line):
    return [n.text if hasattr(n, "text") else n["text"] for n in notes(line)]


def weights(line):
    return [web._weight(n) for n in notes(line)]


def test_tw_note_says_it_may_lose_records_and_is_visible():
    assert any("may lose records" in t for t in texts("asthma.tw."))
    assert min(weights("asthma.tw.")) >= 2


def test_all_field_rules_say_wider_and_are_not_routine():
    for line in ("asthma.mp.", "asthma.hw.", "aspirin.nm."):
        assert any("wider" in t for t in texts(line)), line
        assert min(weights(line)) >= 2, line
