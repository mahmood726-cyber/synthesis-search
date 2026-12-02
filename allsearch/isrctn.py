"""ISRCTN registry, searched live through its documented public XML API.

The API's own document says it is "intended for third parties who wish to make use of
ISRCTN trial data", needs no key, and asks users to be considerate: queries run one after
another, with a low limit while experimenting. This is a search at the moment a user asks:
the answer is shown, with the source named and a link back, and nothing is stored.
Contact details of people are never read: only the fields listed in `_trial` are kept.
"""
import datetime as dt
import http.client
import re
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

from . import ictrp, terms

BASE = "https://www.isrctn.com/"
SITE = BASE
SOURCE = "ISRCTN search"
NS = "{http://www.67bricks.com/isrctn}"
LIMIT = 200  # trials taken from one search; more are reported, never silently dropped
MAX_BYTES = 40_000_000
MAX_FIELD = 500


class IsrctnError(RuntimeError):
    pass


def _http(url, timeout=90):
    request = urllib.request.Request(
        url, headers={"User-Agent": "allsearch/0.1", "Accept": "application/xml"})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return response.read(MAX_BYTES + 1)


def query_text(condition="", intervention="", other=""):
    """The boxes as ISRCTN keyword queries (phrases quoted, joined by AND); one line per
    alternative when the words hold an OR."""
    return " | ".join(terms.anded(a) for a in terms.expand(condition, intervention, other))


def _text(node, path):
    found = node.find(path)
    return " ".join((found.text or "").split()) if found is not None else ""


def _trial(full):
    """The fields kept from one record, in the shape the merged list uses."""
    trial = full.find(NS + "trial")
    if trial is None:
        raise IsrctnError("a record has no trial element")
    ident = trial.get("publicIdentifierCanonical", "")
    if not re.fullmatch(r"ISRCTN\d{1,10}", ident.upper(), flags=re.ASCII):
        raise IsrctnError(f"ISRCTN sent a malformed trial number: {ident[:30]!r}")
    refs = trial.find(NS + "externalRefs")
    other = []
    if refs is not None:
        for tag in ("eudraCTNumber", "clinicalTrialsGovNumber", "protocolSerialNumber"):
            value = _text(refs, NS + tag)
            if value:
                other.append(value)
        secondary = refs.find(NS + "secondaryNumbers")
        if secondary is not None:
            other += [" ".join((n.text or "").split()) for n in secondary if (n.text or "").strip()]
    end = _text(trial, f"{NS}trialDesign/{NS}overallEndDate")[:10]
    # Only a status the register states is shown; a planned end date is not a status.
    status = _text(trial, f"{NS}participants/{NS}recruitmentStatusOverride")
    results = trial.find(NS + "results")
    posted = results is not None and any(
        _text(results, NS + tag) for tag in ("basicReport", "plainEnglishReport"))
    return {
        "id": ident, "register": "ISRCTN",
        "title": _text(trial, f"{NS}trialDescription/{NS}title"),
        "url": f"{SITE}{ident}", "status": status,
        "registered": trial.get("publicIdentifierDateAssigned", "")[:10],
        "processed": trial.get("lastUpdated", "")[:10],
        "type": _text(trial, f"{NS}trialDesign/{NS}primaryStudyDesign"),
        "size": _text(trial, f"{NS}participants/{NS}targetEnrolment"),
        "other_ids": other, "has_results": posted, "other_records": False,
        "references": [], "source": SOURCE, "ends": end,
    }


class Isrctn:
    """One search at a time, a pause between requests, bounded retries; fails closed."""

    def __init__(self, transport=_http, delay=1.0, retries=3, sleep=time.sleep):
        self.transport, self.delay, self.retries, self.sleep = transport, delay, retries, sleep
        self.used = 0

    def _get(self, url):
        problem = ""
        for attempt in range(self.retries):
            self.used += 1
            self.sleep(self.delay)
            try:
                return self.transport(url)
            except urllib.error.HTTPError as error:
                if error.code in (401, 403):
                    raise IsrctnError(f"ISRCTN refused the search (HTTP {error.code}); it may "
                                      "have blocked or changed this access") from error
                if error.code != 429 and error.code < 500:
                    raise IsrctnError(f"ISRCTN refused the search (HTTP {error.code}); check "
                                      "the words, which may use a syntax it does not read") from error
                problem = f"HTTP {error.code}"
            except (OSError, http.client.HTTPException) as error:
                problem = str(error)
            if attempt < self.retries - 1:
                self.sleep(2 ** attempt)
        raise IsrctnError(f"ISRCTN could not be reached after {self.retries} tries: {problem}")

    def _one(self, alternative, limit):
        query = terms.anded(alternative)
        url = BASE + "api/query/format/default?" + urllib.parse.urlencode(
            {"q": query, "limit": int(limit)})
        body = self._get(url)
        if len(body) > MAX_BYTES:
            raise IsrctnError("ISRCTN sent more than this program reads; narrow the search")
        try:
            root = ictrp._root(body.decode("utf-8-sig"))
            if root.tag != NS + "allTrials" or not root.get("totalCount", "").isdigit():
                raise IsrctnError("ISRCTN sent a reply that is not a list of trials")
            trials = [_trial(full) for full in root.findall(NS + "fullTrial")]
            total = int(root.get("totalCount"))
        except IsrctnError:
            raise
        except Exception as error:  # a reply of a shape this program does not know
            raise IsrctnError(f"ISRCTN sent a reply that is not readable ({type(error).__name__})"
                              ) from error
        if len(trials) > total:
            raise IsrctnError("ISRCTN sent more trials than it counted")
        return {"trials": trials, "total": total, "sent": {"q": query},
                "data_timestamp": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}

    def search(self, condition="", intervention="", other="", limit=LIMIT):
        """{trials, total, sent, data_timestamp}. Trials beyond `limit` are counted, not taken."""
        alternatives = terms.expand(condition, intervention, other)
        if not alternatives:
            raise ValueError("give ISRCTN at least one word to look for")
        return terms.combine([self._one(a, limit) for a in alternatives])
