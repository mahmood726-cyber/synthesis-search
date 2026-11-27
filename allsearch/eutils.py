"""Small PubMed E-utilities client. Fails closed and stays within a request budget.

NCBI asks that jobs of more than 100 requests run at weekends or between 9 PM and
5 AM US Eastern time, so the default budget is 100. No email address is sent.
"""
import json
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

BASE = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/"
TOOL = "allsearch"
MAX_BYTES = 20_000_000


class PubMedError(RuntimeError):
    pass


class BudgetExhausted(PubMedError):
    pass


def _http(endpoint, params, timeout=60):
    request = urllib.request.Request(
        BASE + endpoint, data=urllib.parse.urlencode(params).encode("utf-8"),
        headers={"User-Agent": f"{TOOL}/0.1"})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return response.read(MAX_BYTES + 1)


class PubMed:
    def __init__(self, budget=100, delay=0.4, retries=3, transport=_http, sleep=time.sleep):
        self.budget, self.delay, self.retries = budget, delay, retries
        self.transport, self.sleep = transport, sleep
        self.used = 0
        self.warnings = {}

    def _call(self, endpoint, params):
        for attempt in range(self.retries):
            if self.used >= self.budget:
                raise BudgetExhausted(f"request budget of {self.budget} used up")
            self.used += 1
            self.sleep(self.delay)
            try:
                body = self.transport(endpoint, dict(params, db="pubmed", tool=TOOL))
            except urllib.error.HTTPError as error:
                if error.code != 429 and error.code < 500:
                    raise PubMedError(f"PubMed returned HTTP {error.code}") from error
                problem = f"HTTP {error.code}"
            except (OSError, TimeoutError) as error:
                problem = f"{type(error).__name__}: {error}"
            else:
                if len(body) > MAX_BYTES:
                    raise PubMedError("response larger than the size limit")
                return body
            self.sleep(2 ** attempt)
        raise PubMedError(f"PubMed unavailable after {self.retries} attempts: {problem}")

    def search(self, term, retmax=0):
        """Return (count, [pmid]). Records any phrases PubMed says it ignored."""
        body = self._call("esearch.fcgi", {"term": term, "retmax": retmax, "retmode": "json"})
        try:
            result = json.loads(body.decode("utf-8"), strict=False)["esearchresult"]
            if "ERROR" in result:
                raise PubMedError(f"PubMed error: {result['ERROR']}")
            count, ids = int(result["count"]), list(result["idlist"])
        except (ValueError, KeyError, TypeError) as error:
            raise PubMedError("PubMed reply was not the expected search result") from error
        for group in ("errorlist", "warninglist"):
            for kind, values in (result.get(group) or {}).items():
                for value in values:
                    self.warnings[(kind, value)] = None
        return count, ids

    def info(self):
        """Which build of PubMed answered, and when it was last updated."""
        body = self._call("einfo.fcgi", {"retmode": "json"})
        try:
            record = json.loads(body.decode("utf-8"), strict=False)["einforesult"]["dbinfo"]
            record = record[0] if isinstance(record, list) else record
            return {"build": record["dbbuild"], "last_update": record["lastupdate"]}
        except (ValueError, KeyError, TypeError, IndexError) as error:
            raise PubMedError("PubMed database information was not readable") from error

    def matching(self, query, pmids):
        """Which of these PMIDs does the query retrieve?"""
        pmids = list(pmids)
        if not pmids:
            return set()
        found = set()
        for start in range(0, len(pmids), 200):
            chunk = pmids[start:start + 200]
            uids = " OR ".join(f"{p}[uid]" for p in chunk)
            term = f"({uids})" if query is None else f"({query}) AND ({uids})"
            count, ids = self.search(term, retmax=len(chunk))
            if count != len(ids) or not set(ids) <= set(chunk):
                raise PubMedError("PubMed returned an inconsistent PMID check")
            found |= set(ids)
        return found

    def describe(self, pmids):
        """{pmid: {title, year, mesh}} for the records PubMed returns."""
        if not pmids:
            return {}
        body = self._call("efetch.fcgi", {"id": ",".join(pmids), "retmode": "xml"})
        try:
            root = ET.fromstring(body)
        except ET.ParseError as error:
            raise PubMedError("PubMed record reply was not readable XML") from error
        out = {}
        for article in root.iter("PubmedArticle"):
            pmid = article.findtext("./MedlineCitation/PMID")
            title = article.find(".//ArticleTitle")
            year = (article.findtext(".//PubDate/Year")
                    or (article.findtext(".//PubDate/MedlineDate") or "")[:4])
            mesh = [d.text for d in article.findall(".//MeshHeading/DescriptorName") if d.text]
            out[pmid] = {"title": "".join(title.itertext()).strip() if title is not None else "",
                         "year": year or "", "mesh": mesh}
        return out
