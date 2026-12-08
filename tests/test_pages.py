"""The page logic with no server and no sockets: what a browser-only build will call."""
import sys
from pathlib import Path
from urllib.parse import parse_qs

import pytest

from allsearch import eutils, forms, web

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "tests")]
from test_export import pubmed  # noqa: E402  (a PubMed holding invented records)
from test_xray import fake as xray_fake  # noqa: E402

STRATEGY = "1 asthma.ti.\r\n2 wheeze.ti.\r\n3 1 or 2"


def pages(**options):
    options.setdefault("client", lambda: eutils.PubMed(transport=xray_fake, sleep=lambda _: None))
    return web.Pages(web.State(**options))


def body(fields, dropped=()):
    return lambda: ({k: [v] for k, v in fields.items()}, list(dropped))


def test_state_makes_no_socket_and_pages_answer_get():
    p = pages()
    reply = p.get("/", {})
    assert reply.status == 200 and reply.kind == "html" and "What to look for" in reply.body
    assert p.get("/nowhere", {}).status == 404


def test_an_example_loads_into_the_form():
    name = next(iter(web.examples()))
    reply = pages().get("/", parse_qs(f"example={name}"))
    assert reply.status == 200 and "Check the translation" in reply.body


def test_a_capture_started_from_another_site_is_refused():
    assert pages().get("/who/capture", {}, site="cross-site").status == 403


def test_translate_needs_no_search_client():
    p = pages(client=lambda: pytest.fail("PubMed must not be called"))
    reply = p.post("/translate", body({"strategy": STRATEGY}))
    assert reply.status == 200 and "can be searched" in reply.body and "asthma" in reply.body


def test_an_empty_strategy_says_what_to_paste():
    reply = pages().post("/translate", body({"strategy": "  "}))
    assert "Paste your Ovid search lines" in reply.body


def test_run_searches_and_returns_the_results_page():
    reply = pages().post("/run", body({"strategy": "asthma.ti.\nwheeze.ti.\n1 or 2",
                                       "known": "1"}))
    assert reply.status == 200 and "Results for your search" in reply.body


def test_export_gives_a_named_file_reply():
    reply = pages(client=lambda: pubmed()).post(
        "/export", body({"strategy": STRATEGY, "format": "nbib"}))
    assert reply.kind == "file" and reply.status == 200
    assert reply.name.startswith("synthesis-search-pubmed-") and reply.name.endswith("-3-records.nbib")
    assert reply.body.startswith("PMID- 1")


def test_a_refused_strategy_is_not_exported_and_pubmed_is_not_called():
    p = pages(client=lambda: pytest.fail("PubMed must not be called"))
    reply = p.post("/export", body({"strategy": "heparin.in.", "format": "nbib"}))
    assert reply.kind == "html" and "cannot be searched" in reply.body


def test_an_unknown_form_path_is_refused_without_reading_the_body():
    def never():
        raise AssertionError("body must not be read")
    assert pages().post("/elsewhere", never).status == 404


def test_a_body_that_is_too_large_is_answered_and_the_gate_is_released():
    p = pages()

    def too_large():
        raise OverflowError
    assert p.post("/translate", too_large, big=True).status == 413
    assert p.state.gate.acquire(blocking=False)
    p.state.gate.release()


def test_a_badly_formed_form_is_a_400():
    def broken():
        raise forms.FormError("the form could not be read")
    reply = pages().post("/translate", broken)
    assert reply.status == 400 and "could not be read" in reply.body


def test_a_second_large_file_waits_its_turn():
    p = pages()
    assert p.state.gate.acquire(blocking=False)
    try:
        assert p.post("/translate", body({"strategy": STRATEGY}), big=True).status == 503
    finally:
        p.state.gate.release()


def test_a_dropped_file_that_is_not_an_export_is_named_and_refused():
    reply = pages().post("/who", body({}, [("notes.xml", b"<nope/>")]))
    assert "notes.xml" in reply.body and "<html" in reply.body


def test_a_busy_search_is_refused_not_queued():
    p = pages()
    assert p.state.busy.acquire(blocking=False)
    try:
        reply = p.post("/run", body({"strategy": "asthma.ti.", "known": ""}))
        assert "another search is still running" in reply.body
    finally:
        p.state.busy.release()


def test_registers_are_still_asked_when_threads_are_not_available(monkeypatch):
    """A page in a browser cannot start threads: each register is asked when its answer is wanted."""
    import threading

    def no_threads(self):
        raise RuntimeError("can't start new thread")
    monkeypatch.setattr(threading.Thread, "start", no_threads)

    class Reg:
        calls = 0

        def search(self, **terms):
            Reg.calls += 1
            return {"terms": terms}
    ahead = web.Ahead(Reg(), {"condition": "asthma"})
    assert Reg.calls == 0                       # nothing is asked until the answer is wanted
    assert ahead.search(condition="asthma") == {"terms": {"condition": "asthma"}}
    assert ahead.search(condition="asthma") == {"terms": {"condition": "asthma"}}
    assert Reg.calls == 1                       # and only once
    with pytest.raises(ValueError):
        ahead.search(condition="other words")
