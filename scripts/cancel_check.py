"""Regression check for Cancel in app/synthesis-search.html (Chrome via Playwright, fake NCBI replies; nothing real is sent).

1. Ctrl+Enter pressed while a run is on screen must not queue more runs: no request may follow a Cancel.
2. A Cancel pressed within a few milliseconds of Run must send no request at all.
3. A normal run still finishes.        python scripts/cancel_check.py
"""
import sys
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
FAKE = '{"esearchresult":{"count":"1","idlist":["12345678"]},"header":{}}'
READY = "document.getElementById('announce') && /ready|failed/.test(document.getElementById('announce').textContent)"


def session(browser):
    page, count = browser.new_page(), {"n": 0}

    def answer(route):
        count["n"] += 1
        time.sleep(0.4)
        try:
            route.fulfill(status=200, content_type="application/json", body=FAKE)
        except Exception:  # noqa: BLE001 - the request was aborted by the page
            pass
    page.route("**/eutils.ncbi.nlm.nih.gov/**", answer)
    page.goto((ROOT / "app" / "synthesis-search.html").as_uri())
    page.fill("textarea[name=strategy]", "1. asthma.ti,ab.\n2. copd.ti,ab.\n3. 1 or 2")
    page.fill("textarea[name=known]", "12345678")
    return page, count


def main():
    failures = []
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome")
        page, count = session(browser)
        page.click("button:has-text('Run the search')")
        time.sleep(0.8)
        for _ in range(3):
            page.focus("#s")
            page.keyboard.press("Control+Enter")
        page.click("#cancelrun")
        at_cancel = count["n"]
        time.sleep(8)
        if count["n"] != at_cancel or page.locator("#busy.on").count():
            failures.append(f"queued runs fired after Cancel ({at_cancel} -> {count['n']} requests)")
        page, count = session(browser)
        page.click("button:has-text('Run the search')")
        time.sleep(0.02)
        page.click("#cancelrun")
        time.sleep(5)
        if count["n"] != 0:
            failures.append(f"an early Cancel still sent {count['n']} requests")
        page, count = session(browser)
        page.click("button:has-text('Run the search')")
        try:
            page.wait_for_function(READY, timeout=60000)
        except Exception:  # noqa: BLE001
            failures.append("a normal run did not finish")
        browser.close()
    print("FAILED: " + "; ".join(failures) if failures else "Cancel behaves: no queued runs, no request after an early Cancel, a normal run finishes")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
