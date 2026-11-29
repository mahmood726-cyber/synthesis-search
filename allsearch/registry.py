"""ClinicalTrials.gov API v2 (free, no key). Fails closed.

The registry does not read Ovid strategies, so it is searched with its own
condition, intervention and free-text fields. What is sent is reported exactly.
Records are reduced to the fields below; see data/sources.json for the terms.
"""
import http.client
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request

BASE = "https://clinicaltrials.gov/api/v2/"
SITE = "https://clinicaltrials.gov/study/"
FIELDS = ("NCTId", "BriefTitle", "OverallStatus", "StudyType", "DesignAllocation",
          "EnrollmentCount", "EnrollmentType", "PrimaryCompletionDate", "HasResults",
          "Reference")
QUERIES = {"condition": "query.cond", "intervention": "query.intr", "other": "query.term"}
NCT = re.compile(r"NCT\d{8}")
PAGE = 200
LIMIT = 500  # trials taken from one search; more are reported, never silently dropped
MAX_BYTES = 20_000_000
MAX_FIELD = 500


class RegistryError(RuntimeError):
    pass


def _http(url, timeout=60):
    request = urllib.request.Request(
        url, headers={"User-Agent": "allsearch/0.1", "Accept": "application/json"})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return response.read(MAX_BYTES + 1)


def _trial(study):
    protocol = study["protocolSection"]
    identity = protocol["identificationModule"]
    nct = identity["nctId"]
    if not NCT.fullmatch(nct):
        raise RegistryError(f"ClinicalTrials.gov sent a malformed trial number: {nct!r}")
    if not isinstance(study["hasResults"], bool):
        raise RegistryError(f"{nct}: whether results are posted is not readable")
    design = protocol.get("designModule", {})
    status = protocol.get("statusModule", {})
    enrolment = design.get("enrollmentInfo", {})
    references = [(str(r["pmid"]), str(r.get("type", "")))
                  for r in protocol.get("referencesModule", {}).get("references", [])
                  if str(r.get("pmid", "")).isdecimal()]
    return {
        "nct": nct, "title": str(identity.get("briefTitle", "")),
        "status": str(status.get("overallStatus", "")),
        "completion": str(status.get("primaryCompletionDateStruct", {}).get("date", "")),
        "type": str(design.get("studyType", "")),
        "allocation": str(design.get("designInfo", {}).get("allocation", "")),
        "enrolment": enrolment.get("count"),
        "enrolment_type": str(enrolment.get("type", "")),
        "has_results": study["hasResults"], "references": references,
    }


class Registry:
    def __init__(self, transport=_http, delay=0.5, retries=3, sleep=time.sleep):
        self.transport, self.delay, self.retries, self.sleep = transport, delay, retries, sleep
        self.used = 0

    def _get(self, path, params=None):
        url = BASE + path + ("?" + urllib.parse.urlencode(params) if params else "")
        for attempt in range(self.retries):
            self.used += 1
            self.sleep(self.delay)
            try:
                body = self.transport(url)
            except urllib.error.HTTPError as error:
                if error.code != 429 and error.code < 500:
                    raise RegistryError(
                        f"ClinicalTrials.gov refused the search (HTTP {error.code}); check "
                        "brackets and AND/OR in the registry fields") from error
                problem = f"HTTP {error.code}"
            except (OSError, TimeoutError, http.client.HTTPException) as error:
                problem = f"{type(error).__name__}: {error}"
            else:
                if len(body) > MAX_BYTES:
                    raise RegistryError("the registry reply was larger than the size limit")
                try:
                    data = json.loads(body.decode("utf-8"))
                except ValueError as error:
                    raise RegistryError("the registry reply was not readable data") from error
                if not isinstance(data, dict):
                    raise RegistryError("the registry reply had an unexpected shape")
                return data
            self.sleep(2 ** attempt)
        raise RegistryError(
            f"ClinicalTrials.gov unavailable after {self.retries} attempts: {problem}")

    def search(self, condition="", intervention="", other="", limit=LIMIT):
        given = {"condition": condition, "intervention": intervention, "other": other}
        sent = {QUERIES[k]: v.strip()[:MAX_FIELD] for k, v in given.items() if v.strip()}
        if not sent:
            raise ValueError("give the registry a condition, an intervention or other words")
        timestamp = str(self._get("version").get("dataTimestamp", ""))
        if not timestamp:
            raise RegistryError("the registry did not say how current its data are")
        params = dict(sent, fields="|".join(FIELDS), pageSize=min(PAGE, limit),
                      countTotal="true")
        trials, total, tokens = {}, None, set()
        while len(trials) < limit:
            data = self._get("studies", params)
            try:
                if total is None:
                    total = int(data["totalCount"])
                for study in data["studies"]:
                    trial = _trial(study)
                    if len(trials) < limit:
                        trials[trial["nct"]] = trial
            except (KeyError, TypeError, ValueError, AttributeError) as error:
                raise RegistryError("the registry reply did not have the expected fields") \
                    from error
            token = data.get("nextPageToken")
            if not token or not data["studies"]:
                break
            if token in tokens:
                raise RegistryError("the registry repeated a page of results")
            tokens.add(token)
            params = dict(params, pageToken=token)
        if len(trials) < min(total, limit):
            raise RegistryError(
                f"the registry reported {total} trials but sent only {len(trials)}")
        return {"sent": sent, "data_timestamp": timestamp, "total": total,
                "trials": list(trials.values())}
