"""EU Clinical Trials Information System (CTIS), searched live through the public search
that its own website uses.

This endpoint is NOT documented by EMA: it is what euclinicaltrials.eu itself calls for
every visitor, and open-source tools (for example the R package ctrdata) use it too. It
may change without notice, so every reply is checked and a surprise stops the search with
a message rather than a guess. A search runs at the moment a user asks, one request at a
time with a pause; the answer is shown, with the source named and a link back, and
nothing is stored. Contact details are never read: only the fields in `_trial` are kept.
"""
import datetime as dt
import json
import re
import time
import urllib.error
import urllib.request

URL = "https://euclinicaltrials.eu/ctis-public-api/search"
VIEW = "https://euclinicaltrials.eu/ctis-public/view/"
SOURCE = "CTIS search"
REGISTER = "Clinical Trials Information System"
PAGE = 50
LIMIT = 200  # trials taken from one search; more are reported, never silently dropped
MAX_BYTES = 20_000_000
MAX_FIELD = 500
NUMBER = re.compile(r"\d{4}-\d{6}-\d{2}-\d{2}")
# Checked on 2 December 2026 against the full record of one trial for each code. Others are
# shown as a code, not guessed.
STATUS = {3: "Authorised", 4: "Authorised", 5: "Authorised", 8: "Ended"}


class CtisError(RuntimeError):
    pass


def _post(url, payload, timeout=90):
    request = urllib.request.Request(
        url, data=json.dumps(payload).encode(), method="POST",
        headers={"Content-Type": "application/json", "Accept": "application/json",
                 "User-Agent": "allsearch/0.1"})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return response.read(MAX_BYTES + 1)


def _clean(text):
    return " ".join(text.replace('"', " ").split())[:MAX_FIELD]


def criteria(condition="", intervention="", other=""):
    """The boxes as CTIS's own fields, which it joins with AND (checked 2 December 2026:
    heart failure 138 trials, sacubitril 16 by text, both 10). Its single "all words"
    field reads several words as a phrase, so the condition goes in the condition field
    and the intervention in the text search; "other words" are used when no intervention
    is given."""
    out = {}
    if condition.strip():
        out["medicalCondition"] = _clean(condition)
    text = intervention.strip() or other.strip()
    if text:
        out["containAll"] = _clean(text)
    return out


def _day(text):
    """A day as CTIS writes it (31/07/2026), as 2026-07-31; anything else is kept as is."""
    try:
        return dt.datetime.strptime(text, "%d/%m/%Y").date().isoformat()
    except (ValueError, TypeError):
        return text if isinstance(text, str) else ""


def _trial(item):
    """The fields kept from one result, in the shape the merged list uses."""
    number = item.get("ctNumber") if isinstance(item, dict) else None
    if not isinstance(number, str) or not NUMBER.fullmatch(number):
        raise CtisError(f"CTIS sent a malformed trial number: {str(number)[:30]!r}")
    code = item.get("ctStatus")
    return {
        "id": number, "register": REGISTER,
        "title": " ".join(str(item.get("ctTitle") or item.get("shortTitle") or "").split()),
        "url": VIEW + number,
        "status": STATUS.get(code, f"CTIS status code {code}" if code is not None else ""),
        "registered": "", "processed": _day(item.get("lastUpdated")),
        "type": str(item.get("trialPhase") or ""),
        "size": str(item.get("totalNumberEnrolled") or ""),
        "other_ids": [], "has_results": item.get("resultsFirstReceived") == "Yes",
        "other_records": False, "references": [], "source": SOURCE,
    }


class Ctis:
    """One search at a time, a pause between requests, bounded retries; fails closed."""

    def __init__(self, transport=_post, delay=1.0, retries=3, sleep=time.sleep):
        self.transport, self.delay, self.retries, self.sleep = transport, delay, retries, sleep
        self.used = 0

    def _page(self, query, page, size):
        payload = {"pagination": {"page": page, "size": size},
                   "sort": {"property": "decisionDate", "direction": "DESC"},
                   "searchCriteria": query}
        for attempt in range(self.retries):
            self.used += 1
            self.sleep(self.delay)
            try:
                body = self.transport(URL, payload)
                break
            except urllib.error.HTTPError as error:
                if error.code != 429 and error.code < 500:
                    raise CtisError(f"CTIS refused the search (HTTP {error.code})") from error
                problem = f"HTTP {error.code}"
            except OSError as error:
                problem = str(error)
            self.sleep(2 ** attempt)
        else:
            raise CtisError(f"CTIS could not be reached after {self.retries} tries: {problem}")
        if len(body) > MAX_BYTES:
            raise CtisError("CTIS sent more than this program reads; narrow the search")
        try:
            data = json.loads(body.decode("utf-8"))
            total = int(data["pagination"]["totalRecords"])
            more = bool(data["pagination"]["nextPage"])
            results = data["data"]
            if not isinstance(results, list):
                raise TypeError
        except (ValueError, KeyError, TypeError, UnicodeDecodeError) as error:
            raise CtisError("CTIS sent a reply this program does not recognise: its "
                            "public search may have changed") from error
        return total, more, [_trial(item) for item in results]

    def search(self, condition="", intervention="", other="", limit=LIMIT):
        """{trials, total, sent, data_timestamp}. Trials beyond `limit` are counted, not taken."""
        query = criteria(condition, intervention, other)
        if not query:
            raise ValueError("give CTIS at least one word to look for")
        trials, page, total = [], 1, 0
        while True:
            total, more, got = self._page(query, page, min(PAGE, limit))
            trials += got
            if not more or not got or len(trials) >= limit:
                break
            page += 1
        trials = trials[:limit]
        if len(trials) > total:
            raise CtisError("CTIS sent more trials than it counted")
        return {"trials": trials, "total": total, "sent": query,
                "data_timestamp": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}
