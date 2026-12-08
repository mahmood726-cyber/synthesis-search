"""Check the page's privacy promise: which hosts does app/synthesis-search.html contact in a full session?

Runs Chrome through Playwright with NCBI and ClinicalTrials.gov answered by fake replies (nothing real is sent),
logs every request, and fails if any host other than eutils.ncbi.nlm.nih.gov (and clinicaltrials.gov when registry
words are given) is contacted. Run after any change to the page:  python scripts/network_check.py
"""
import sys
from pathlib import Path
from urllib.parse import urlparse

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
ALLOWED = {"eutils.ncbi.nlm.nih.gov", "clinicaltrials.gov"}
FAKE = '{"esearchresult":{"count":"1","idlist":["12345678"]},"header":{},"result":{"uids":[]}}'


def main():
    contacted = {}
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome")
        page = browser.new_context().new_page()

        def log(request):
            parts = urlparse(request.url)
            if parts.scheme == "file":
                return   # the page itself
            key = parts.netloc or parts.scheme
            contacted[key] = contacted.get(key, 0) + 1
        page.on("request", log)
        page.route("**/eutils.ncbi.nlm.nih.gov/**", lambda r: r.fulfill(status=200, content_type="application/json", body=FAKE))
        page.route("**/clinicaltrials.gov/**", lambda r: r.fulfill(status=200, content_type="application/json", body='{"studies":[]}'))
        page.goto((ROOT / "app" / "synthesis-search.html").as_uri())
        page.fill("textarea[name=strategy]", "1. asthma.ti,ab.\n2. exp Asthma/\n3. 1 or 2")
        page.fill("textarea[name=known]", "12345678")
        page.click("#theme")
        page.check("#keepdraft")
        page.click("button:has-text('Check the translation')")
        page.wait_for_timeout(500)
        page.click("button:has-text('Run the search')")
        page.wait_for_function("document.getElementById('announce') && /ready|failed/.test("
                               "document.getElementById('announce').textContent)", timeout=60000)
        browser.close()
    print("hosts contacted:", contacted)
    other = {h: n for h, n in contacted.items() if h and h not in ALLOWED}
    if other:
        print("UNEXPECTED hosts:", other)
        return 1
    print("only the allowed hosts were contacted")
    return 0


if __name__ == "__main__":
    sys.exit(main())
