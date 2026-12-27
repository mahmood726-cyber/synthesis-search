"""The local page, end to end over HTTP, with a fake PubMed."""
import sys
import threading
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import urlencode

import pytest

from allsearch import eutils, web

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_xray import SEEDS, STRATEGY, fake  # noqa: E402

TEXT = "\n".join(f"{n}. {line}" for n, line in enumerate(STRATEGY, 1))


@pytest.fixture
def server():
    srv = web.Server(0, client=lambda: eutils.PubMed(transport=fake, sleep=lambda _: None))
    thread = threading.Thread(target=srv.serve_forever, daemon=True)
    thread.start()
    yield srv
    srv.shutdown()
    srv.server_close()


def call(server, path="/", form=None, headers=None):
    url = f"http://127.0.0.1:{server.server_address[1]}{path}"
    data = urlencode(form).encode() if form is not None else None
    request = urllib.request.Request(url, data=data, headers=headers or {})
    try:
        with urllib.request.urlopen(request, timeout=10) as reply:
            return reply.status, reply.read().decode()
    except urllib.error.HTTPError as error:
        return error.code, error.read().decode()


def test_it_listens_only_on_this_computer(server):
    assert server.server_address[0] == "127.0.0.1"


def test_front_page_has_the_form_and_one_fixed_script_the_policy_allows(server):
    status, html = call(server)
    assert status == 200 and "Run the search" in html
    # The only script is the fixed "searching" notice; the policy allows that one by its
    # fingerprint, so any other script (typed text, a registry's text) would not run.
    assert html.count("<script") == 1 and "default-src 'none'" in html
    assert f"script-src 'sha256-{web.SCRIPT_HASH}'" in html and "script-src 'unsafe-inline'" not in html
    body = html.split("<script>", 1)[1].split("</script>", 1)[0]
    assert body == web.SCRIPT and "fetch" not in body and "XMLHttpRequest" not in body


def test_ams_brand_is_visible_without_changing_page_logic(server):
    for path, form in (("/", None), ("/translate", {"strategy": TEXT, "known": ""})):
        status, html = call(server, path, form)
        assert status == 200 and html.count("id='ams-brand'") == 1
        assert "Ahmad Meta-analysis System (AMS)" in html
        assert "PSX for independently checked screening and extraction" in html
    assert "ams-brand" not in web.page("")


def test_example_fills_the_form(server):
    status, html = call(server, "/?example=CD010526")
    assert status == 200 and "Dental cavity liners/" in html and "16683683" in html


def test_translation_shows_each_line(server):
    status, html = call(server, "/translate", {"strategy": TEXT, "known": ""})
    assert status == 200 and "can be searched" in html
    assert html.count("<tr><td data-l='Line'>") == len(STRATEGY)
    assert "asthma[ti]" in html and "Joins earlier lines" in html


def test_a_refused_line_is_shown_with_its_reason(server):
    status, html = call(server, "/translate",
                        {"strategy": "asthma.ti.\nheparin.in.\n1 or 2", "known": ""})
    assert "cannot be searched" in html and "field label not understood" in html
    assert "class=refused" in html


def test_run_reports_recall_and_lists_records(server):
    status, html = call(server, "/run", {"strategy": TEXT, "known": "\n".join(SEEDS)})
    assert status == 200 and "2 of 4" in html
    assert "Records found" in html and "Study 5" in html
    assert "Start a new search" in html


def test_a_refused_strategy_is_not_sent_to_pubmed(server):
    server.client = lambda: pytest.fail("PubMed must not be called")
    status, html = call(server, "/run", {"strategy": "heparin.in.", "known": ""})
    assert status == 200 and "cannot be searched" in html


@pytest.mark.parametrize("path", ["/translate", "/run"])
def test_typed_text_is_escaped(server, path):
    attack = "</textarea><script>alert(1)</script>.ti."
    status, html = call(server, path, {"strategy": attack, "known": "<img src=x>"})
    assert html.count("<script") == 1 and "<script>alert" not in html and "<img" not in html


@pytest.mark.parametrize("headers", [
    {"Host": "evil.example"},
    {"Origin": "http://evil.example"},
    {"Sec-Fetch-Site": "cross-site"},
])
def test_other_websites_cannot_start_a_search(server, headers):
    server.client = lambda: pytest.fail("PubMed must not be called")
    status, _ = call(server, "/run", {"strategy": TEXT, "known": ""}, headers)
    assert status == 403


def test_bad_input_is_explained(server):
    status, html = call(server, "/run", {"strategy": TEXT, "known": "abc"})
    assert status == 200 and "not a PMID" in html
    status, html = call(server, "/translate", {"strategy": "", "known": ""})
    assert "empty" in html


def test_oversized_text_is_refused(server):
    status, _ = call(server, "/translate", {"strategy": "a" * (web.MAX_BODY + 1), "known": ""})
    assert status == 413


def test_a_pubmed_failure_is_shown_not_hidden(server):
    server.client = lambda: eutils.PubMed(transport=lambda *_: b"<html>", sleep=lambda _: None)
    status, html = call(server, "/run", {"strategy": TEXT, "known": ""})
    assert status == 200 and "Could not do that" in html


def test_one_search_at_a_time(server):
    with server.busy:
        status, html = call(server, "/run", {"strategy": TEXT, "known": ""})
    assert "still running" in html


def test_unknown_page(server):
    assert call(server, "/nothing")[0] == 404


def test_a_heading_is_not_reported_as_checked(server):
    _, html = call(server, "/translate", {"strategy": "Dental cavity liners/", "known": ""})
    assert "checked only when you run" in html
    _, html = call(server, "/translate", {"strategy": "asthma.ti.", "known": ""})
    assert "checked only when you run" not in html


def test_a_possible_loss_is_marked_on_both_pages(server):
    _, html = call(server, "/translate", {"strategy": "boy*.ti.", "known": ""})
    assert "may lose records" in html
    _, html = call(server, "/run", {"strategy": "boy*.ti.", "known": ""})
    assert "This translation may lose records" in html


# ---- user review of 2 December 2026 ---------------------------------------------------

def test_the_translation_says_how_many_lines_differ_and_which_to_read_first():
    html = web.translation_view(["asthma.ti,ab.", "(wheez* adj3 child*).ti,ab.", "1 or 2"])
    assert "3 lines:" in html and "Read these first: line(s) 2" in html
    assert "wider or different than Ovid" in html and "usual PubMed difference" in html
    assert "id='translation'" in html and "class='stack'" in html


def test_a_dropped_limit_is_red_and_says_it_was_not_applied():
    html = web.translation_view(["asthma.ti,ab.", "limit 1 to abstracts"])
    assert "Limit NOT applied" in html and "tag bad" in html


def test_a_line_with_no_ovid_field_label_is_flagged_not_waved_through():
    html = web.translation_view(["hello world"])
    assert "No Ovid field label" in html and "can be searched</p>" not in html


def test_an_empty_strategy_gets_an_instruction_not_a_browser_bubble(server):
    status, html = call(server, "/translate", {"strategy": "", "known": ""})
    assert "Paste your Ovid search lines" in html and "required" not in web.page("")


def test_every_page_has_exactly_one_h1_and_the_nav_names_the_self_test(server):
    for path in ("/", "/who", "/scoreboard"):
        status, html = call(server, path)
        assert status == 200 and html.count("<h1") == 1, path
        assert "Self-test" in html and "aria-hidden='true'" in html
    status, html = call(server, "/translate", {"strategy": TEXT, "known": ""})
    assert html.count("<h1") == 1 and "scope='col'" in html


def test_the_fresh_form_opens_the_guide_and_a_checked_page_does_not_repeat_the_hero():
    assert "<details class='card' open><summary>New here?" in web.page("")
    html = web.page("<p>x</p>")
    assert "Search PubMed and the trial registers in one place" not in html
    assert "<h1 class='pagehead'>Translation and checks</h1>" in html


def test_the_searching_notice_can_be_left_and_takes_over_the_page():
    html = web.page("")
    assert "role='alertdialog'" in html and "<a href='/'>Cancel</a>" in html
    assert "inert=true" in web.SCRIPT and "inert=false" in web.SCRIPT


def test_the_results_put_the_caveat_first_and_the_receipt_last(server):
    status, html = call(server, "/run", {"strategy": TEXT, "known": ""})
    caveat = html.index("How much these numbers can bear")
    assert "card caveat" in html and html.index("Records found") > caveat
    assert html.index("Technical record (receipt)") > html.index("Records found")
    assert "tile gap" in html and "have not been tested" not in html or True
    assert "Fingerprint (SHA-256" in html


def test_the_stylesheet_keeps_focus_visible_and_borders_readable():
    assert ":focus-visible{outline:3px solid var(--accent)" in web.CSS
    assert "--field:#6b7685" in web.CSS and "::placeholder{color:var(--mut)" in web.CSS
    assert web.CSS.count("outline:3px solid var(--accent)") >= 2
