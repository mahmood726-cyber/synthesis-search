"""EU Clinical Trials Register (EudraCT, the older EU register), searched live through the
public search page its website serves to every visitor.

The register has no API. Its terms ask users to name it ("EU Clinical Trials Register") and
to show the date the data were accessed; they do not bar automated queries, and the site has
no robots file. This reads the page a visitor sees: one request at a time with a pause,
twenty trials a page, a limit on pages, the answer shown with the source and a link back,
nothing stored. The page layout is not a promise: the count, every trial's number and the
shape of each block are checked, and a surprise stops the search with a message. Sponsor
names, contacts and the like are never read: only the fields in `_trial` are kept.
"""
import datetime as dt
import html as htmllib
import http.client
import re
import time
import urllib.error
import urllib.parse
import urllib.request

from . import terms

BASE = "https://www.clinicaltrialsregister.eu/ctr-search/"
SOURCE = "EU CTR search"
REGISTER = "EU Clinical Trials Register"
PAGE = 20
LIMIT = 100  # trials taken from one search (five pages); more are reported, never dropped
MAX_BYTES = 5_000_000
MAX_FIELD = 300
NUMBER = re.compile(r"\d{4}-\d{6}-\d{2}")
COUNT = re.compile(r"(\d[\d,]*)\s+result\(s\)\s+found", re.IGNORECASE)
NONE = re.compile(r"no\s+(?:clinical\s+trials|results)\s+(?:were\s+)?found|0\s+result\(s\)", re.IGNORECASE)


class EuctrError(RuntimeError):
    pass


def _http(url, timeout=90):
    request = urllib.request.Request(
        url, headers={"User-Agent": "allsearch/0.1", "Accept": "text/html"})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return response.read(MAX_BYTES + 1)


def query_text(condition="", intervention="", other=""):
    """The boxes as queries in the register's syntax (phrases quoted, joined by AND); one
    line per alternative when the words hold an OR."""
    return " | ".join(terms.anded(a) for a in terms.expand(condition, intervention, other))


MAX_BLOCK = 100_000  # one trial's block on the page; a larger one is not a normal page


def _plain(fragment):
    return " ".join(htmllib.unescape(re.sub(r"<[^>]{0,2000}>", " ", fragment)).split())


def _trial(block, accessed):
    """The fields kept from one result block, in the shape the merged list uses."""
    if len(block) > MAX_BLOCK:
        raise EuctrError("a result is larger than a normal page: it may have changed")
    number = re.search(r'name="enchx"\s+value="([^"]*)"', block)
    if not number or not NUMBER.fullmatch(number.group(1)):
        raise EuctrError("a result has no recognisable EudraCT number: the page may have changed")
    ident = number.group(1)
    title = re.search(r"Full Title:</span>(.*?)</td>", block, re.DOTALL)
    protocol = re.search(r"Sponsor Protocol Number:</span>(.*?)</td>", block, re.DOTALL)
    statuses = [_plain(s) for s in
                re.findall(r'<span class="status">\(([^<]{0,120})\)</span>', block)]
    countries = re.findall(rf'href="(/ctr-search/trial/{re.escape(ident)}/[A-Za-z0-9-]+)"', block)
    counts = {}
    for s in statuses:
        counts[s] = counts.get(s, 0) + 1
    status = ("; ".join(f"{k} ({v})" for k, v in counts.items()) if len(counts) > 1
              else next(iter(counts), ""))
    shown = _plain(protocol.group(1)) if protocol else ""
    return {
        "id": ident, "register": REGISTER, "title": _plain(title.group(1)) if title else "",
        "url": ("https://www.clinicaltrialsregister.eu" + countries[0]) if countries
        else BASE + "search?query=" + ident,
        "status": status, "registered": "", "processed": "", "type": "", "size": "",
        "other_ids": [shown] if shown else [],
        "has_results": bool(re.search(r'Trial results:</span>\s*<a\b', block)),
        "other_records": False, "references": [], "source": SOURCE, "accessed": accessed,
    }


class Euctr:
    """One search at a time, a pause between requests, bounded retries; fails closed."""

    def __init__(self, transport=_http, delay=1.0, retries=3, sleep=time.sleep):
        self.transport, self.delay, self.retries, self.sleep = transport, delay, retries, sleep
        self.used = 0

    def _page(self, query, page, accessed):
        url = BASE + "search?" + urllib.parse.urlencode({"query": query}) + (
            f"&page={page}" if page > 1 else "")
        problem = ""
        for attempt in range(self.retries):
            self.used += 1
            self.sleep(self.delay)
            try:
                body = self.transport(url)
                break
            except urllib.error.HTTPError as error:
                if error.code in (401, 403):
                    raise EuctrError(f"the register refused the search (HTTP {error.code}); it "
                                     "may have blocked or changed this access") from error
                if error.code != 429 and error.code < 500:
                    raise EuctrError(f"the register refused the search (HTTP {error.code})") from error
                problem = f"HTTP {error.code}"
            except (OSError, http.client.HTTPException) as error:
                problem = str(error)
            if attempt < self.retries - 1:
                self.sleep(2 ** attempt)
        else:
            raise EuctrError(f"the register could not be reached after {self.retries} tries: {problem}")
        if len(body) > MAX_BYTES:
            raise EuctrError("the register sent more than this program reads; narrow the search")
        text = body.decode("utf-8", "replace")
        found = COUNT.search(text)
        blocks = text.split('<table class="result">')[1:]
        if not found:
            if NONE.search(text) and not blocks:
                return 0, []
            raise EuctrError("the register's page is not in the form this program knows: it may "
                             "have changed")
        total = int(found.group(1).replace(",", ""))
        if total and not blocks:
            raise EuctrError("the register counted trials but listed none: its page may have "
                             "changed")
        return total, [_trial(block, accessed) for block in blocks]

    def _one(self, query, limit, accessed):
        trials, page, total, seen = [], 1, 0, set()
        while True:
            total, got = self._page(query, page, accessed)
            if any(t["id"] in seen for t in got):
                raise EuctrError("the register sent the same trials twice: its page may have "
                                 "changed")
            seen.update(t["id"] for t in got)
            trials += got
            if not got or len(trials) >= min(limit, total):
                break
            page += 1
        trials = trials[:limit]
        if len(trials) > total:
            raise EuctrError("the register listed more trials than it counted")
        return {"trials": trials, "total": total, "sent": {"query": query},
                "data_timestamp": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}

    def search(self, condition="", intervention="", other="", limit=LIMIT):
        """{trials, total, sent, data_timestamp}. Trials beyond `limit` are counted, not taken."""
        alternatives = terms.expand(condition, intervention, other)
        if not alternatives:
            raise ValueError("give the EU register at least one word to look for")
        accessed = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d")
        return terms.combine([self._one(terms.anded(a), limit, accessed) for a in alternatives])
