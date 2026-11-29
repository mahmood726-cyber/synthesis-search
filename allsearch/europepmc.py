"""Europe PMC search (free, no key). Fails closed. See data/sources.json for terms."""
import http.client
import json
import time
import urllib.error
import urllib.parse
import urllib.request

URL = "https://www.ebi.ac.uk/europepmc/webservices/rest/searchPOST"
SITE = "https://europepmc.org/article/"
MAX_BYTES = 20_000_000
CHUNK = 100  # PMIDs checked per request
DOI_CHUNK = 50
MOST = 1000  # records one request can return


class EuropePMCError(RuntimeError):
    pass


def _http(params, timeout=90):
    request = urllib.request.Request(
        URL, data=urllib.parse.urlencode(params).encode("utf-8"),
        headers={"User-Agent": "allsearch/0.1",
                 "Content-Type": "application/x-www-form-urlencoded"})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return response.read(MAX_BYTES + 1)


class EuropePMC:
    def __init__(self, transport=_http, delay=0.3, retries=3, sleep=time.sleep):
        self.transport, self.delay, self.retries, self.sleep = transport, delay, retries, sleep
        self.used = 0

    def _post(self, params):
        for attempt in range(self.retries):
            self.used += 1
            self.sleep(self.delay)
            try:
                body = self.transport(params)
            except urllib.error.HTTPError as error:
                if error.code != 429 and error.code < 500:
                    raise EuropePMCError(
                        f"Europe PMC refused the search (HTTP {error.code})") from error
                problem = f"HTTP {error.code}"
            except (OSError, TimeoutError, http.client.HTTPException) as error:
                problem = f"{type(error).__name__}: {error}"
            else:
                if len(body) > MAX_BYTES:
                    raise EuropePMCError("the Europe PMC reply was larger than the size limit")
                return body
            self.sleep(2 ** attempt)
        raise EuropePMCError(f"Europe PMC unavailable after {self.retries} attempts: {problem}")

    def search(self, query, size=100):
        """{total, results}; each result has id, source, pmid, doi, title and year."""
        if not query.strip():
            raise ValueError("the Europe PMC search is empty")
        body = self._post({"query": query, "format": "json", "resultType": "lite",
                           "pageSize": size, "synonym": "true"})
        try:
            data = json.loads(body.decode("utf-8"))
            total = int(data["hitCount"])
            results = [{"id": str(r["id"]), "source": str(r["source"]),
                        "pmid": str(r.get("pmid", "")), "doi": str(r.get("doi", "")),
                        "title": str(r.get("title", "")), "year": str(r.get("pubYear", ""))}
                       for r in data["resultList"]["result"]]
        except (ValueError, KeyError, TypeError, AttributeError) as error:
            raise EuropePMCError("the Europe PMC reply did not have the expected fields") \
                from error
        if len(results) != min(total, size):
            raise EuropePMCError(
                f"Europe PMC reported {total} records but sent {len(results)} of the first {size}")
        return {"total": total, "results": results}

    def dois(self, dois):
        """Which of these DOIs (lower case) does some record carry?"""
        dois, found = list(dois), set()
        for start in range(0, len(dois), DOI_CHUNK):
            chunk = dois[start:start + DOI_CHUNK]
            out = self.search(" OR ".join(f'DOI:"{d}"' for d in chunk), size=MOST)
            if out["total"] > MOST:
                raise EuropePMCError("too many records for one DOI check")
            found.update({r["doi"].lower() for r in out["results"]} & set(chunk))
        return found

    def matching(self, query, pmids):
        """Which of these PubMed records does the query retrieve? None asks which exist."""
        pmids, found = list(pmids), set()
        for start in range(0, len(pmids), CHUNK):
            chunk = pmids[start:start + CHUNK]
            wanted = "SRC:MED AND (" + " OR ".join(f"EXT_ID:{p}" for p in chunk) + ")"
            term = wanted if query is None else f"({query}) AND ({wanted})"
            out = self.search(term, size=len(chunk))
            ids = {r["id"] for r in out["results"]}
            if not ids <= set(chunk):
                raise EuropePMCError("Europe PMC returned an inconsistent PMID check")
            found |= ids
        return found
