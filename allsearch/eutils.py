"""Small PubMed E-utilities client. Fails closed and stays within a request budget.

NCBI asks that jobs of more than 100 requests run at weekends or between 9 PM and
5 AM US Eastern time, so the default budget is 100 and the real client refuses to go
past that at other times. No email address is sent.
"""
import datetime as dt
import http.client
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

BASE = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/"
TOOL = "allsearch"
MAX_BYTES = 20_000_000
PEAK_BUDGET = 100  # largest job NCBI accepts at any time of day


class PubMedError(RuntimeError):
    pass


class BudgetExhausted(PubMedError):
    pass


def _nth_sunday(year, month, nth):
    first = dt.date(year, month, 1)
    return first + dt.timedelta(days=(6 - first.weekday()) % 7 + 7 * (nth - 1))


def off_peak(now):
    """Is this aware datetime a weekend, or 9 PM-5 AM, in US Eastern time?"""
    now = now.astimezone(dt.timezone.utc)
    # Daylight time runs from 07:00 UTC, 2nd Sunday of March, to 06:00 UTC,
    # 1st Sunday of November (written out: Windows ships no time zone database).
    starts = dt.datetime.combine(_nth_sunday(now.year, 3, 2), dt.time(7), dt.timezone.utc)
    ends = dt.datetime.combine(_nth_sunday(now.year, 11, 1), dt.time(6), dt.timezone.utc)
    eastern = now - dt.timedelta(hours=4 if starts <= now < ends else 5)
    return eastern.weekday() >= 5 or eastern.hour >= 21 or eastern.hour < 5


def _utc_now():
    return dt.datetime.now(dt.timezone.utc)


def _http(endpoint, params, timeout=60):
    request = urllib.request.Request(
        BASE + endpoint, data=urllib.parse.urlencode(params).encode("utf-8"),
        headers={"User-Agent": f"{TOOL}/0.1"})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return response.read(MAX_BYTES + 1)


class PubMed:
    def __init__(self, budget=PEAK_BUDGET, delay=0.4, retries=3, transport=_http,
                 sleep=time.sleep, clock=_utc_now, polite=None):
        self.budget, self.delay, self.retries = budget, delay, retries
        self.transport, self.sleep, self.clock = transport, sleep, clock
        self.polite = transport is _http if polite is None else polite
        self.used = 0
        self.warnings = {}
        if self.polite and budget > PEAK_BUDGET and not off_peak(clock()):
            raise PubMedError(
                f"a job of more than {PEAK_BUDGET} requests is for weekends or 9 PM-5 AM "
                "US Eastern time (NCBI policy); it is not off-peak now")

    def _call(self, endpoint, params):
        for attempt in range(self.retries):
            if self.used >= self.budget:
                raise BudgetExhausted(f"request budget of {self.budget} used up")
            if self.polite and self.used >= PEAK_BUDGET and not off_peak(self.clock()):
                raise BudgetExhausted("off-peak hours ended during a large job")
            self.used += 1
            self.sleep(self.delay)
            try:
                body = self.transport(endpoint, {"db": "pubmed", **params, "tool": TOOL})
            except urllib.error.HTTPError as error:
                if error.code != 429 and error.code < 500:
                    raise PubMedError(f"PubMed returned HTTP {error.code}") from error
                problem = f"HTTP {error.code}"
            except (OSError, TimeoutError, http.client.HTTPException) as error:
                problem = f"{type(error).__name__}: {error}"
            else:
                if len(body) > MAX_BYTES:
                    raise PubMedError("response larger than the size limit")
                return body
            self.sleep(2 ** attempt)
        raise PubMedError(f"PubMed unavailable after {self.retries} attempts: {problem}")

    def search(self, term, retmax=0):
        """Return (count, [pmid]). Records any phrases PubMed says it ignored."""
        for attempt in range(self.retries):
            body = self._call("esearch.fcgi",
                              {"term": term, "retmax": retmax, "retmode": "json"})
            if b"Search Backend failed" not in body or attempt == self.retries - 1:
                break
            self.sleep(2 ** attempt)  # a temporary fault sent inside a normal reply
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

    def matching(self, query, pmids, size=200):
        """Which of these PMIDs does the query retrieve? size PMIDs per request."""
        pmids = list(pmids)
        if not pmids:
            return set()
        found = set()
        for start in range(0, len(pmids), size):
            chunk = pmids[start:start + size]
            uids = " OR ".join(f"{p}[uid]" for p in chunk)
            term = f"({uids})" if query is None else f"({query}) AND ({uids})"
            count, ids = self.search(term, retmax=len(chunk))
            if count != len(ids) or not set(ids) <= set(chunk):
                raise PubMedError("PubMed returned an inconsistent PMID check")
            found |= set(ids)
        return found

    def mesh_heading(self, name):
        """The one MeSH heading that lists this name among its terms, or None."""
        wanted = name.strip().lower()
        body = self._call("esearch.fcgi", {"db": "mesh", "term": f'"{wanted}"[MeSH Terms]',
                                           "retmax": 20, "retmode": "json"})
        ids, complete = self._mesh_ids(body)
        if not complete:
            return None  # too many to know that only one lists this name
        matches = [r["terms"][0] for r in self._mesh_records(ids)
                   if wanted in (t.lower() for t in r["terms"])]
        return matches[0] if len(matches) == 1 else None

    def narrower_drug_classes(self, names):
        """{name: [headings]} for the names that have narrower drug-action headings.

        MeSH tree D27 holds the headings PubMed can search as a pharmacological action.
        """
        wanted = sorted({n.strip().lower() for n in names})
        if not wanted:
            return {}
        body = self._call("esearch.fcgi", {
            "db": "mesh", "retmax": 500, "retmode": "json",
            "term": " OR ".join(f'"{n}"[MeSH Terms]' for n in wanted)})
        ids, complete = self._mesh_ids(body)
        if not complete:
            raise PubMedError("too many MeSH records to list: narrower drug classes unknown")
        records = self._mesh_records(ids)
        out = {}
        for name in wanted:
            found = [r for r in records if name in (t.lower() for t in r["terms"])]
            if len(found) != 1:
                continue
            below, seen, level = set(), set(), found[0]["drug_children"]
            while level:
                seen.update(level)
                children = self._mesh_records(level)
                below.update(c["terms"][0] for c in children)
                level = sorted({k for c in children for k in c["drug_children"]} - seen)
            if below:
                out[name] = sorted(below)
        return out

    @staticmethod
    def _mesh_ids(body):
        """(identifiers, whether that is all of them) from a MeSH search reply."""
        try:
            result = json.loads(body.decode("utf-8"), strict=False)["esearchresult"]
            ids = list(result["idlist"])
            return ids, int(result.get("count", len(ids))) <= len(ids)
        except (ValueError, KeyError, TypeError) as error:
            raise PubMedError("PubMed MeSH reply was not readable") from error

    def _mesh_records(self, ids):
        """The headings (not other kinds of MeSH record) among these ids."""
        if not ids:
            return []
        body = self._call("esummary.fcgi", {"db": "mesh", "id": ",".join(ids),
                                            "retmode": "json"})
        try:
            result = json.loads(body.decode("utf-8"), strict=False)["result"]
            out = []
            for uid in result["uids"]:
                record = result[uid]
                if record["ds_recordtype"] != "descriptor":
                    continue
                terms = list(record["ds_meshterms"])
                if not terms:
                    raise PubMedError("PubMed sent a MeSH heading without a name")
                children = {str(child) for link in record.get("ds_idxlinks", [])
                            if link["treenum"].startswith("D27.") for child in link["children"]}
                out.append({"terms": terms, "drug_children": sorted(children)})
        except (ValueError, KeyError, TypeError, AttributeError) as error:
            raise PubMedError("PubMed MeSH reply was not readable") from error
        return out

    def entry_date(self, pmid):
        """The day a record entered PubMed, as YYYY/MM/DD."""
        body = self._call("efetch.fcgi", {"id": pmid, "retmode": "xml"})
        try:
            for article in ET.fromstring(body).iter("PubmedArticle"):
                if article.findtext("./MedlineCitation/PMID") != str(pmid):
                    continue
                date = article.find("./PubmedData/History/PubMedPubDate[@PubStatus='entrez']")
                year, month, day = (int(date.findtext(k)) for k in ("Year", "Month", "Day"))
                return dt.date(year, month, day).strftime("%Y/%m/%d")
        except (ET.ParseError, AttributeError, TypeError, ValueError) as error:
            raise PubMedError(f"no readable entry date for PMID {pmid}") from error
        raise PubMedError(f"PubMed did not return PMID {pmid}")

    def describe(self, pmids, size=200):
        """{pmid: {title, abstract, keywords, year, mesh, ncts, registry_ids, dois}} for the records returned.

        ncts are the ClinicalTrials.gov numbers the record carries as secondary IDs;
        registry_ids are all its secondary IDs, from any source, in capitals.
        """
        pmids, out = list(pmids), {}
        for start in range(0, len(pmids), size):
            body = self._call("efetch.fcgi", {"id": ",".join(pmids[start:start + size]),
                                              "retmode": "xml"})
            try:
                root = ET.fromstring(body)
            except ET.ParseError as error:
                raise PubMedError("PubMed record reply was not readable XML") from error
            if root.tag != "PubmedArticleSet" or root.find(".//ERROR") is not None:
                raise PubMedError("PubMed sent an error instead of the records")
            for article in root.iter("PubmedArticle"):
                pmid = article.findtext("./MedlineCitation/PMID")
                title = article.find(".//ArticleTitle")
                year = (article.findtext(".//PubDate/Year")
                        or (article.findtext(".//PubDate/MedlineDate") or "")[:4])
                mesh = [d.text for d in article.findall(".//MeshHeading/DescriptorName") if d.text]
                ncts = [n.text.strip().upper() for bank in article.findall(".//DataBank")
                        if bank.findtext("DataBankName") == "ClinicalTrials.gov"
                        for n in bank.iter("AccessionNumber") if n.text]
                # The record's own DOIs only: its reference list carries others.
                dois = [e.text for e in article.findall(
                    "./PubmedData/ArticleIdList/ArticleId[@IdType='doi']")]
                dois += [e.text for e in article.findall(
                    "./MedlineCitation/Article/ELocationID[@EIdType='doi']")]
                carried = {n.text.strip().upper()
                           for n in article.findall(".//DataBank//AccessionNumber") if n.text}
                abstract = " ".join("".join(e.itertext()).strip()
                                    for e in article.findall(".//Abstract/AbstractText"))
                keywords = " ".join("".join(e.itertext()).strip()
                                    for e in article.findall(".//KeywordList/Keyword"))
                out[pmid] = {"title": "".join(title.itertext()).strip()
                             if title is not None else "",
                             "abstract": abstract, "keywords": keywords,
                             "year": year or "", "mesh": mesh, "ncts": sorted(set(ncts)),
                             "registry_ids": sorted(carried),
                             "dois": sorted({d.strip().lower() for d in dois if d})}
        return out

    def texts(self, pmids, size=200):
        """{pmid: {ti, ab, ot, kw, mh, nm: [text]}} for the journal records PubMed sends.

        The fields the Ovid word rules need. Book records are not returned.
        """
        pmids, out = [str(p) for p in pmids], {}
        for start in range(0, len(pmids), size):
            chunk = pmids[start:start + size]
            body = self._call("efetch.fcgi", {"id": ",".join(chunk), "retmode": "xml"})
            try:
                root = ET.fromstring(body)
            except ET.ParseError as error:
                raise PubMedError("PubMed record reply was not readable XML") from error
            if root.tag != "PubmedArticleSet" or root.find(".//ERROR") is not None:
                raise PubMedError("PubMed sent an error instead of the records")
            for article in root.iter("PubmedArticle"):
                citation = article.find("MedlineCitation")
                pmid = None if citation is None else citation.findtext("PMID")
                if pmid not in chunk:
                    raise PubMedError("PubMed sent a record that was not asked for")

                def every(path, node=citation):
                    return ["".join(e.itertext()).strip() for e in node.findall(path)]

                # Abstracts, with their section labels, in any language PubMed holds.
                parts = [f"{e.get('Label', '')} {''.join(e.itertext())}".strip()
                         for path in ("Article/Abstract/AbstractText",
                                      "OtherAbstract/AbstractText")
                         for e in citation.findall(path)]
                out[pmid] = {
                    "ti": every("Article/ArticleTitle"),
                    "ab": [" ".join(parts)],
                    "ot": every("Article/VernacularTitle"),
                    "kw": every("KeywordList/Keyword"),
                    "mh": [t for heading in citation.findall("MeshHeadingList/MeshHeading")
                           for t in ("".join(e.itertext()).strip() for e in heading)],
                    "nm": (every("ChemicalList/Chemical/NameOfSubstance")
                           + every("SupplMeshList/SupplMeshName")),
                }
        return out

    def medline(self, pmids, size=200):
        """Every one of these records in PubMed's MEDLINE text format (.nbib)."""
        pmids, parts = [str(p) for p in pmids], []
        for start in range(0, len(pmids), size):
            chunk = pmids[start:start + size]
            body = self._call("efetch.fcgi", {"id": ",".join(chunk), "rettype": "medline",
                                              "retmode": "text"})
            try:
                text = body.decode("utf-8")
            except UnicodeDecodeError as error:
                raise PubMedError("PubMed records were not readable text") from error
            sent = re.findall(r"^PMID- (\d+)\s*$", text, re.M)
            if sorted(sent) != sorted(chunk):
                missing = len(set(chunk) - set(sent))
                raise PubMedError(f"PubMed did not send exactly the records asked for "
                                  f"({missing} missing of {len(chunk)}); nothing was saved")
            parts.append(text.strip("\r\n").replace("\r\n", "\n"))
        return "\n\n".join(parts) + "\n" if parts else ""
