"""Where keyboard focus lands after each action in the built app. No network is used.

A keyboard or screen-reader user should be taken to what changed, not back to the top.
Run:  python scripts/focus_check.py
"""
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

APP = (Path(__file__).resolve().parents[1] / "app" / "synthesis-search.html").as_uri()
GOOD = "exp Asthma/\nwheez*.tw.\n1 or 2"
UNREADABLE = "1 exp Asthma/\n3 wheez*.tw."
FOCUSED = "() => { const e = document.activeElement; return [e.tagName, e.id, e.className, e.textContent.slice(0, 60)]; }"


def press(page, name):
    button = page.get_by_role("button", name=name).first
    button.focus()
    page.keyboard.press("Enter")


def main():
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome")
        page = browser.new_page()
        # Requests to outside services fail at once, which is what the failure case needs.
        page.route("**/*", lambda r: r.continue_() if r.request.url.startswith("file:") else r.abort())

        def after(strategy, button, shown):
            page.goto(APP)
            page.locator("textarea").first.fill(strategy)
            page.locator("#k").scroll_into_view_if_needed()   # a person who has scrolled down the form
            press(page, button)
            page.wait_for_selector(shown, timeout=90000)
            page.wait_for_timeout(300)
            return page.evaluate(FOCUSED)

        found = {
            "check": after(GOOD, "Check the translation", "#translation"),
            "check, unreadable": after(UNREADABLE, "Check the translation", "main .card.bad"),
            "run, failed": after(GOOD, "Run the search", "main .card.bad"),
        }
        on_screen = page.evaluate("() => { const r = document.querySelector('main .card.bad').getBoundingClientRect();"
                                  " return r.top >= 0 && r.top < innerHeight; }")
        # A strategy that reads but cannot be searched: its reason comes with the translation.
        after("asthma.zz.", "Run the search", "#translation")
        refused = page.evaluate("() => { const r = document.getElementById('translation').getBoundingClientRect();"
                                " return r.top >= 0 && r.top < innerHeight / 2; }")
        # Cancel while a search is waiting: focus goes back to the Run button.
        page.goto(APP)
        page.locator("textarea").first.fill(GOOD)
        press(page, "Run the search")
        press(page, "Cancel")
        page.wait_for_timeout(300)
        found["cancel"] = page.evaluate(FOCUSED)
        browser.close()
    wanted = {
        "check": lambda f: f[1] == "translation",
        "check, unreadable": lambda f: "bad" in f[2].split(),
        "run, failed": lambda f: "bad" in f[2].split(),
        "cancel": lambda f: f[0] == "BUTTON" and f[3].startswith("Run the search"),
    }
    wrong = [name for name, where in found.items() if not wanted[name](where)]
    print(f"{'ok' if on_screen else 'WRONG':5} run, failed: the reason is on screen")
    print(f"{'ok' if refused else 'WRONG':5} run, refused: the reason is on screen")
    for name, where in found.items():
        print(f"{'WRONG' if name in wrong else 'ok':5} {name}: {where[0]} id={where[1]!r} {where[3]!r}")
    return 1 if wrong or not on_screen or not refused else 0


if __name__ == "__main__":
    sys.exit(main())
