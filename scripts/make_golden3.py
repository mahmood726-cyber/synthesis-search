"""Record what the Python ClinicalTrials.gov layer does, for the JavaScript port (stage 3).

js/golden/golden3.json holds two oracles:

1. Pure cases: terms.py on many typed boxes, the registry preview, the edit form with the three
   registry boxes, the translate page with them, the receipt's ClinicalTrials.gov part, and the
   trial page (studies_view.render) given hand-made inputs.
2. Record and replay: scenarios run the real Python registry client (registry.Registry), the
   study linker (studies.link), the trial section (studies_view.section), the whole results page
   (web.run_view) and the page-level run flow, against fakes of ClinicalTrials.gov and PubMed whose
   every request (a URL for the registry, an endpoint and parameters for PubMed) and reply or
   failure is recorded. The JavaScript test replays them in the same order and must make the same
   requests, wait the same times, count the same, and produce equal results and string-identical
   HTML.

The corpus is generated here (hash-seeded, so it is repeatable); the sealed and held-out benchmark
sets are NOT used. The clock is fixed (as in make_golden2.py).

    python scripts/make_golden3.py            writes js/golden/golden3.json
"""
import copy
import hashlib
import http.client
import json
import re
import sys
import threading
import urllib.error
from pathlib import Path
from urllib.parse import parse_qs, urlsplit
from xml.sax.saxutils import escape as xml_escape

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tests"), str(ROOT / "scripts")]

import make_golden  # noqa: E402
import make_golden2 as g2  # noqa: E402  (fixes the clock for xray, receipt and web)
from allsearch import (eutils, inputs, receipt, registry, studies, studies_view, terms,  # noqa: E402
                       web)
import test_xray  # noqa: E402

studies_view.dt = g2.FAKE_DT
NOTE = make_golden.NOTE
OUT = ROOT / "js" / "golden" / "golden3.json"
H = g2.H
jsonable = g2.jsonable
capture = g2.capture
synth = g2.synth
failing = g2.failing


def pmid_text(n):
    return str(n)


# ---- recording the registry ----------------------------------------------------------------
class UrlRecorder:
    """Wraps a registry transport (url -> bytes) and logs every request with its reply or failure."""

    def __init__(self, inner):
        self.inner, self.log = inner, []

    def __call__(self, url):
        entry = {"url": url}
        try:
            body = self.inner(url)
        except urllib.error.HTTPError as error:
            entry["error"] = {"kind": "http", "status": error.code}
            self.log.append(entry)
            raise
        except (OSError, TimeoutError, http.client.HTTPException) as error:
            entry["error"] = {"kind": "network", "name": type(error).__name__, "message": str(error)}
            self.log.append(entry)
            raise
        except Exception as error:  # a fault the client does not handle: recorded, then raised
            entry["error"] = {"kind": "other", "name": type(error).__name__, "message": str(error)}
            self.log.append(entry)
            raise
        text = body.decode("utf-8", errors="replace") if isinstance(body, bytes) else body
        if len(text) > 1_000_000 and len(set(text)) == 1:
            entry["body_fill"] = [text[0], len(text)]
        else:
            entry["body"] = text
        self.log.append(entry)
        return body


# ---- the registry's records ----------------------------------------------------------------
def study(nct, references=(), results=False, title=None, status="COMPLETED", stype="INTERVENTIONAL",
          allocation="RANDOMIZED", count=40, ctype="ACTUAL", completion="2020-05"):
    protocol = {
        "identificationModule": {"nctId": nct, "briefTitle": title if title is not None else f"Trial {nct}"},
        "statusModule": {"overallStatus": status},
        "designModule": {"studyType": stype, "designInfo": {"allocation": allocation},
                         "enrollmentInfo": {"count": count, "type": ctype}},
        "referencesModule": {"references": [{"pmid": p, "type": kind} for p, kind in references]}}
    if completion:
        protocol["statusModule"]["primaryCompletionDateStruct"] = {"date": completion}
    return {"hasResults": results, "protocolSection": protocol}


GONE = object()


def patched(item, path, value):
    """A copy of a record with the value at path replaced (or the key removed when GONE)."""
    item = copy.deepcopy(item)
    node = item
    for key in path[:-1]:
        node = node[key]
    if value is GONE:
        del node[path[-1]]
    else:
        node[path[-1]] = value
    return item


STAMP = "2026-11-27T10:00:05"


def reg_fake(found, total=None, size=200, stamp=STAMP):
    """ClinicalTrials.gov v2 over a list of studies: pages of up to `size`, tokens are offsets."""
    def get(url):
        parts = urlsplit(url)
        if parts.path.endswith("/version"):
            return json.dumps({"dataTimestamp": stamp}).encode()
        query = parse_qs(parts.query)
        start = int(query.get("pageToken", ["0"])[0])
        step = min(size, int(query["pageSize"][0]))
        data = {"studies": found[start:start + step]}
        if "pageToken" not in query:
            data["totalCount"] = len(found) if total is None else total
        if start + step < len(found):
            data["nextPageToken"] = str(start + step)
        return json.dumps(data).encode()
    return get


def scripted(*replies):
    """A registry that answers its requests, in order, with these (bytes, dict or an exception)."""
    state = {"n": 0}

    def get(url):
        reply = replies[min(state["n"], len(replies) - 1)]
        state["n"] += 1
        if isinstance(reply, BaseException):
            raise reply
        return reply if isinstance(reply, bytes) else json.dumps(reply).encode()
    return get


VERSION = {"dataTimestamp": STAMP}


def page(*studies_, total=None, token=None, **extra):
    data = {"studies": list(studies_)}
    if total is not None:
        data["totalCount"] = total
    if token is not None:
        data["nextPageToken"] = token
    data.update(extra)
    return data


def http_error(code):
    return urllib.error.HTTPError("https://clinicaltrials.gov/api/v2/studies", code, "no", {}, None)


def url_error():
    return urllib.error.URLError("[Errno 11001] getaddrinfo failed")


def flaky_reg(inner, failures):
    """Fail the first len(failures) requests, then answer."""
    state = {"n": 0}

    def get(url):
        if state["n"] < len(failures):
            error = failures[state["n"]]
            state["n"] += 1
            raise error
        return inner(url)
    return get


def reg_after(inner, n, error):
    state = {"n": 0}

    def get(url):
        state["n"] += 1
        if state["n"] > n:
            raise error
        return inner(url)
    return get


# ---- PubMed for linking --------------------------------------------------------------------
NAMED = re.compile(r"\((.*)\) AND clinicaltrials\.gov\[si\]", re.S)
WITH_QUERY = re.compile(r"\((.*)\) AND \(((?:\d+\[uid\])(?: OR \d+\[uid\])*)\)", re.S)


def esearch(count, ids):
    return json.dumps({"esearchresult": {"count": str(count), "idlist": ids}}).encode()


def articles(ids, carries, bad=()):
    out = []
    for p in ids:
        number = int(p) if p.isdigit() else 0
        title = (f"Paper {p}" if number % 7 else f"Paper <b>{p}</b> & \"q\" 'x' é")
        date = (f"<PubDate><Year>{2000 + number % 24}</Year></PubDate>" if number % 5
                else "<PubDate><MedlineDate>2011 Jan-Feb</MedlineDate></PubDate>")
        banks = ""
        if carries.get(p):
            shaped = [(n.lower() + " " if number % 3 == 0 else n) for n in carries[p]]
            banks = ("<PubmedData><DataBankList><DataBank><DataBankName>ClinicalTrials.gov</DataBankName>"
                     "<AccessionNumberList>"
                     + "".join(f"<AccessionNumber>{n}</AccessionNumber>" for n in shaped)
                     + "</AccessionNumberList></DataBank></DataBankList></PubmedData>")
        out.append(f"<PubmedArticle><MedlineCitation><PMID>{p}</PMID><Article><Journal><JournalIssue>"
                   f"{date}</JournalIssue></Journal><ArticleTitle>{xml_escape(title)}</ArticleTitle></Article>"
                   f"</MedlineCitation>{banks}</PubmedArticle>")
    return ("<?xml version=\"1.0\" ?>\n<PubmedArticleSet>" + "".join(out) + "</PubmedArticleSet>").encode()


def hybrid(inner=None, carries=None, named=None, named_count=None, in_search=None, si_extra=0,
           missing=(), xml_body=None, si_fail=None):
    """A PubMed that answers the trial-linking requests from what it is told and passes everything
    else (the strategy's own searches) to `inner`."""
    carries = carries or {}

    def transport(endpoint, params):
        if endpoint == "esearch.fcgi" and params.get("db") == "pubmed":
            term = params["term"]
            m = NAMED.fullmatch(term)
            if m:
                ids = list(named or [])
                count = len(ids) if named_count is None else named_count
                return esearch(count, ids[:params["retmax"]])
            if "[si]" in term and "[uid]" not in term:
                if si_fail is not None:
                    return failing(si_fail)(endpoint, params)
                wanted = set(re.findall(r"(NCT\d+)\[si\]", term))
                ids = [p for p, numbers in carries.items() if wanted & {n.upper() for n in numbers}]
                return esearch(len(ids) + si_extra, ids[:params["retmax"]])
            if in_search is not None and "[uid]" in term:
                found = WITH_QUERY.fullmatch(term)
                query = found.group(1) if found else None
                ids = [p for p in re.findall(r"(\d+)\[uid\]", term) if in_search(query, p)]
                return esearch(len(ids), ids)
        if endpoint == "efetch.fcgi" and params.get("rettype") != "medline":
            if xml_body is not None:
                return xml_body
            return articles([p for p in params["id"].split(",") if p not in missing], carries)
        return inner(endpoint, params)
    return transport


def world(tag, n, universe=60):
    """n invented trials, the papers that carry some of their numbers, and papers naming other trials."""
    trials, carries, named = [], {}, []
    for i in range(n):
        nct = f"NCT{i + 1:08d}"
        refs = []
        for k in range(H(tag, "nr", i) % 4):
            p = str(1 + H(tag, "rp", i, k) % universe)
            kind = ["RESULT", "DERIVED", "BACKGROUND", "", "OTHER"][H(tag, "rk", i, k) % 5]
            refs.append((p, kind))
        trials.append(study(nct, refs, results=H(tag, "hr", i) % 3 == 0,
                            status=["COMPLETED", "RECRUITING", "NOT_YET_RECRUITING", ""][H(tag, "st", i) % 4],
                            stype=["INTERVENTIONAL", "OBSERVATIONAL", "EXPANDED_ACCESS"][H(tag, "ty", i) % 3],
                            allocation=["RANDOMIZED", "NON_RANDOMIZED", "NA", ""][H(tag, "al", i) % 4],
                            count=[None, 0, 40, 1234567][H(tag, "en", i) % 4],
                            ctype=["ACTUAL", "ESTIMATED", ""][H(tag, "et", i) % 3],
                            completion=["", "2020-05", "2019-11-30"][H(tag, "co", i) % 3],
                            title=[f"Trial of drug {i}", f"<i>Odd</i> & \"quoted\" 'trial' {i}", "", f"Étude {i} ☃"][H(tag, "ti", i) % 4]))
        if H(tag, "car", i) % 3 == 0:
            carries.setdefault(str(1 + H(tag, "cp", i) % universe), []).append(nct)
    for j in range(H(tag, "on") % 5 + 1):
        p = str(1 + H(tag, "op", j) % universe)
        carries.setdefault(p, []).append(f"NCT9{j:07d}")
        named.append(p)
    for p in list(carries)[:3]:
        if p not in named:
            named.append(p)
    return trials, carries, named


def rate_in(tag, rate):
    return lambda q, p: H(tag, "in", p) % 100 < rate


# ---- the scenarios -------------------------------------------------------------------------
SCENARIOS = []


def no_pubmed(endpoint, params):
    raise AssertionError(f"PubMed was asked: {endpoint} {params}")


def no_registry(url):
    raise AssertionError(f"the registry was asked: {url}")


def join_threads():
    """The registry search a run starts ahead may still be going when the run ends."""
    for thread in threading.enumerate():
        if thread is not threading.current_thread():
            thread.join(30)


def app_flow(fn):
    return g2.app_flow(fn)


def clean(terms_):
    """What web.post does to the three boxes."""
    return {name: (terms_ or {}).get(name, "").strip("\r\n") for name, _ in web.REGISTRY_FIELDS}


def app_checked3(strategy, raw, terms_):
    return (web.counts_note(inputs.counts_removed(strategy), inputs.notes_removed(strategy),
                            inputs.headers_removed(strategy))
            + web.translation_view(raw) + web.register_preview(terms_))


def app_run3(strategy, known, client, registry_client, counts, terms_):
    def go():
        raw = g2.app_read(strategy)
        studies_ = inputs.pmids(known, "Known studies")
        if len(studies_) > web.MAX_PMIDS:
            raise ValueError(f"at most {web.MAX_PMIDS} known studies can be given here")
        boxes = clean(terms_)
        if not web.translation(raw)[-1]["query"]:
            return {"status": 200, "html": app_checked3(strategy, raw, boxes)}
        return {"status": 200, "html": web.run_view(raw, studies_, client, boxes, registry_client, "",
                                                    None, typed=strategy, line_counts=counts)}
    return app_flow(go)


def call_search(client, registry_client, a):
    return registry_client.search(**a)


def call_link(client, registry_client, a):
    kwargs = {"named_limit": a["named_limit"]} if "named_limit" in a else {}
    return studies.link(client, a["query"], a["trials"], **kwargs)


def call_link_render(client, registry_client, a):
    linked = studies.link(client, a["query"], a["found"]["trials"])
    return {"linked": linked, "html": studies_view.render(a["found"], linked)}


def call_section(client, registry_client, a):
    return studies_view.section(client, a["query"], a["terms"], registry_client, a.get("limit"))


def call_run_view(client, registry_client, a):
    return web.run_view(a["lines"], a["known"], client, a["terms"], registry_client, "", None,
                        typed=a.get("typed"), line_counts=a.get("line_counts", False))


CALLS = {
    "registry_search": call_search, "link": call_link, "link_render": call_link_render,
    "section": call_section, "run_view": call_run_view,
    "app_run": lambda c, r, a: app_run3(a["text"], a["known"], c, r, a.get("counts", False), a["terms"]),
}


def scenario(name, fn, args, pubmed=None, reg=None, popts=None, ropts=None):
    popts, ropts = dict(popts or {}), dict(ropts or {})
    pub = g2.Recorder(pubmed or no_pubmed)
    rec = UrlRecorder(reg or no_registry)
    psleeps, rsleeps = [], []
    holder = {}

    def go():
        holder["client"] = eutils.PubMed(transport=pub, sleep=psleeps.append, **popts)
        holder["registry"] = registry.Registry(transport=rec, sleep=rsleeps.append, **ropts)
        return CALLS[fn](holder["client"], holder["registry"], args)

    outcome = capture(go)
    join_threads()
    client, registry_client = holder.get("client"), holder.get("registry")
    SCENARIOS.append({
        "name": name, "call": {"fn": fn, "args": jsonable(args)},
        "pubmed": {"opts": popts, "requests": pub.log, "sleeps": psleeps,
                   "used": client.used if client else None},
        "registry": {"opts": ropts, "requests": rec.log, "sleeps": rsleeps,
                     "used": registry_client.used if registry_client else None},
        "outcome": outcome})


def build_registry_scenarios():
    A, B, C, D = (f"NCT0000000{n}" for n in range(1, 5))
    s3 = [study(A), study(B), study(C)]
    scenario("search paged, one box", "registry_search", {"condition": " caries "}, reg=reg_fake(s3, size=2))
    scenario("search all three boxes", "registry_search",
             {"condition": "asthma", "intervention": "salbutamol", "other": "children \"exact phrase\" OR x"},
             reg=reg_fake(s3))
    scenario("search other only", "registry_search", {"other": "sacubitril"}, reg=reg_fake([study(A)]))
    scenario("search intervention only", "registry_search", {"intervention": "a & b = c+d/e?"},
             reg=reg_fake([study(A)]))
    scenario("search unicode and spaces", "registry_search",
             {"condition": "  Café ☃ \U0001d518  ", "other": "नमस्ते éè"},
             reg=reg_fake([study(A)]))
    for n in (499, 500, 501, 700):
        scenario(f"search field of {n} characters", "registry_search", {"other": "x" * n}, reg=reg_fake([study(A)]))
    scenario("search field cut inside a surrogate pair", "registry_search",
             {"condition": "a" * 499 + "\U0001d518\U0001d518"}, reg=reg_fake([study(A)]))
    scenario("search blank boxes", "registry_search", {"condition": " ", "intervention": "\t", "other": ""})
    scenario("search no boxes", "registry_search", {})
    scenario("search whitespace newline", "registry_search", {"other": "\n  \r\n"})
    scenario("search none found", "registry_search", {"condition": "zzz"}, reg=reg_fake([]))
    many = [study(f"NCT{n:08d}", [(str(n), "RESULT")]) for n in range(1, 451)]
    scenario("search 450 trials in three pages", "registry_search", {"condition": "x"}, reg=reg_fake(many))
    huge = [study(f"NCT{n:08d}") for n in range(1, 651)]
    scenario("search 650 trials: the limit of 500 is hit", "registry_search", {"condition": "x"}, reg=reg_fake(huge))
    seven = [study(f"NCT{n:08d}") for n in range(1, 8)]
    scenario("search limit 2 of 5", "registry_search", {"condition": "x", "limit": 2},
             reg=reg_fake(seven[:5], size=2))
    scenario("search limit 5 over pages of 2", "registry_search", {"condition": "x", "limit": 5},
             reg=reg_fake(seven, size=2))
    scenario("search limit 1", "registry_search", {"condition": "x", "limit": 1}, reg=reg_fake(seven))
    scenario("search limit 0", "registry_search", {"condition": "x", "limit": 0}, reg=reg_fake(seven))
    scenario("search limit 7 exactly", "registry_search", {"condition": "x", "limit": 7}, reg=reg_fake(seven, size=3))
    scenario("search total smaller than taken", "registry_search", {"condition": "x"},
             reg=reg_fake(seven[:3], total=1))
    scenario("search total larger than sent", "registry_search", {"condition": "x"},
             reg=reg_fake(seven[:2], total=5))
    scenario("search total larger, limit smaller than sent", "registry_search", {"condition": "x", "limit": 1},
             reg=reg_fake(seven[:2], total=5))
    scenario("search duplicate trial on a page", "registry_search", {"condition": "x"},
             reg=scripted(VERSION, page(study(A, title="first"), study(B), study(A, title="second"), total=3)))
    scenario("search duplicate trial across pages", "registry_search", {"condition": "x"},
             reg=scripted(VERSION, page(study(A, title="first"), study(B), total=3, token="p2"),
                          page(study(A, title="second"), study(C))))
    scenario("search duplicates reach the limit", "registry_search", {"condition": "x", "limit": 2},
             reg=scripted(VERSION, page(study(A), study(A), study(B), total=3)))
    # malformed records
    base = study(A, [("1", "RESULT")])
    bad_records = {
        "short number": study("NCT1"), "long number": study("NCT123456789"), "lower case number": study("nct00000001"),
        "arabic digits": study("NCT٠٠٠٠٠٠٠١"),
        "fullwidth digits": study("NCT０００００００１"),
        "number with newline": study("NCT00000001\n"), "number not text": patched(base, ["protocolSection", "identificationModule", "nctId"], 12345678),
        "number null": patched(base, ["protocolSection", "identificationModule", "nctId"], None),
        "no protocol": {"hasResults": True}, "empty protocol": {"hasResults": True, "protocolSection": {}},
        "protocol is a list": {"hasResults": True, "protocolSection": []},
        "no identification": patched(base, ["protocolSection", "identificationModule"], GONE),
        "no hasResults": patched(base, ["hasResults"], GONE), "hasResults text": patched(base, ["hasResults"], "true"),
        "hasResults number": patched(base, ["hasResults"], 1), "hasResults null": patched(base, ["hasResults"], None),
        "study is a string": "NCT00000001", "study is null": None, "study is a list": [base],
        "no design module": patched(base, ["protocolSection", "designModule"], GONE),
        "design module null": patched(base, ["protocolSection", "designModule"], None),
        "design module text": patched(base, ["protocolSection", "designModule"], "x"),
        "status module a list": patched(base, ["protocolSection", "statusModule"], []),
        "no status module": patched(base, ["protocolSection", "statusModule"], GONE),
        "completion struct null": patched(base, ["protocolSection", "statusModule", "primaryCompletionDateStruct"], None),
        "completion date number": patched(base, ["protocolSection", "statusModule", "primaryCompletionDateStruct"], {"date": 2020}),
        "design info text": patched(base, ["protocolSection", "designModule", "designInfo"], "RANDOMIZED"),
        "design info null": patched(base, ["protocolSection", "designModule", "designInfo"], None),
        "enrolment null": patched(base, ["protocolSection", "designModule", "enrollmentInfo"], None),
        "enrolment empty": patched(base, ["protocolSection", "designModule", "enrollmentInfo"], {}),
        "enrolment count null": patched(base, ["protocolSection", "designModule", "enrollmentInfo", "count"], None),
        "enrolment count text": patched(base, ["protocolSection", "designModule", "enrollmentInfo", "count"], "forty <b>"),
        "enrolment count list": patched(base, ["protocolSection", "designModule", "enrollmentInfo", "count"], [1, "a"]),
        "enrolment count dict": patched(base, ["protocolSection", "designModule", "enrollmentInfo", "count"], {"a": None}),
        "enrolment count true": patched(base, ["protocolSection", "designModule", "enrollmentInfo", "count"], True),
        "enrolment count zero": patched(base, ["protocolSection", "designModule", "enrollmentInfo", "count"], 0),
        "enrolment type number": patched(base, ["protocolSection", "designModule", "enrollmentInfo", "type"], 7),
        "title null": patched(base, ["protocolSection", "identificationModule", "briefTitle"], None),
        "title number": patched(base, ["protocolSection", "identificationModule", "briefTitle"], 12),
        "title list": patched(base, ["protocolSection", "identificationModule", "briefTitle"], ["a", {"b": None}, True]),
        "title missing": patched(base, ["protocolSection", "identificationModule", "briefTitle"], GONE),
        "title text with quotes": patched(base, ["protocolSection", "identificationModule", "briefTitle"], "It's a \"title\" \\ é \U0001d518"),
        "references null": patched(base, ["protocolSection", "referencesModule", "references"], None),
        "references module null": patched(base, ["protocolSection", "referencesModule"], None),
        "references empty text": patched(base, ["protocolSection", "referencesModule", "references"], ""),
        "references text": patched(base, ["protocolSection", "referencesModule", "references"], "ab"),
        "references empty dict": patched(base, ["protocolSection", "referencesModule", "references"], {}),
        "references dict": patched(base, ["protocolSection", "referencesModule", "references"], {"pmid": "1"}),
        "references number": patched(base, ["protocolSection", "referencesModule", "references"], 5),
        "references item text": patched(base, ["protocolSection", "referencesModule", "references"], ["1"]),
        "references item null": patched(base, ["protocolSection", "referencesModule", "references"], [None]),
        "references no module": patched(base, ["protocolSection", "referencesModule"], GONE),
    }
    for label, record in bad_records.items():
        scenario(f"record: {label}", "registry_search", {"condition": "x"},
                 reg=scripted(VERSION, page(record, total=1)))
    pmids = {"arabic digit": "٣", "int": 123, "true": True, "float": 1.5, "null": None, "padded": "12 ",
             "letters": "abc", "empty": "", "list": [1], "negative": "-5", "plus": "+5", "zero": "0",
             "leading zeros": "007", "fullwidth": "１２", "superscript": "²", "underscore": "1_0"}
    refs = [{"pmid": v, "type": "RESULT"} for v in pmids.values()]
    refs += [{"type": "DERIVED"}, {"pmid": "9"}, {"pmid": "10", "type": None}, {"pmid": "11", "type": 5},
             {"pmid": "12", "type": ["a"]}, {"pmid": "13", "type": "result"}, {"pmid": "14", "type": "BACKGROUND"}]
    scenario("record: every kind of reference", "registry_search", {"condition": "x"},
             reg=scripted(VERSION, page(patched(base, ["protocolSection", "referencesModule", "references"], refs), total=1)))
    scenario("record: more than six references", "registry_search", {"condition": "x"},
             reg=scripted(VERSION, page(study(A, [(str(n), "RESULT" if n % 2 else "DERIVED") for n in range(1, 12)]),
                                        total=1)))
    # pages and totals
    scenario("page: total as text", "registry_search", {"condition": "x"}, reg=scripted(VERSION, page(study(A), total="1")))
    scenario("page: total with spaces", "registry_search", {"condition": "x"}, reg=scripted(VERSION, page(study(A), total=" 1 ")))
    scenario("page: total as float", "registry_search", {"condition": "x"}, reg=scripted(VERSION, page(study(A), total=1.9)))
    scenario("page: total true", "registry_search", {"condition": "x"}, reg=scripted(VERSION, page(study(A), total=True)))
    scenario("page: total text not a number", "registry_search", {"condition": "x"}, reg=scripted(VERSION, page(study(A), total="many")))
    scenario("page: total null", "registry_search", {"condition": "x"}, reg=scripted(VERSION, page(study(A), total=None, totalCount=None)))
    scenario("page: total list", "registry_search", {"condition": "x"}, reg=scripted(VERSION, page(study(A), totalCount=[1])))
    scenario("page: total missing", "registry_search", {"condition": "x"}, reg=scripted(VERSION, page(study(A))))
    scenario("page: total huge float", "registry_search", {"condition": "x"}, reg=scripted(VERSION, b'{"studies": [], "totalCount": 1e999}'))
    scenario("page: total zero, no studies", "registry_search", {"condition": "x"}, reg=scripted(VERSION, page(total=0)))
    scenario("page: total negative", "registry_search", {"condition": "x"}, reg=scripted(VERSION, page(study(A), total=-3)))
    scenario("page: studies missing", "registry_search", {"condition": "x"}, reg=scripted(VERSION, {"totalCount": 1}))
    scenario("page: studies null", "registry_search", {"condition": "x"}, reg=scripted(VERSION, {"totalCount": 1, "studies": None}))
    scenario("page: studies empty text", "registry_search", {"condition": "x"}, reg=scripted(VERSION, {"totalCount": 0, "studies": ""}))
    scenario("page: studies text", "registry_search", {"condition": "x"}, reg=scripted(VERSION, {"totalCount": 1, "studies": "abc"}))
    scenario("page: studies empty dict", "registry_search", {"condition": "x"}, reg=scripted(VERSION, {"totalCount": 0, "studies": {}}))
    scenario("page: studies dict", "registry_search", {"condition": "x"}, reg=scripted(VERSION, {"totalCount": 1, "studies": {"a": 1}}))
    scenario("page: studies number", "registry_search", {"condition": "x"}, reg=scripted(VERSION, {"totalCount": 1, "studies": 3}))
    scenario("page: token and no studies", "registry_search", {"condition": "x"},
             reg=scripted(VERSION, page(total=5, token="t1"), page(study(A))))
    scenario("page: token on the last page", "registry_search", {"condition": "x"},
             reg=scripted(VERSION, page(study(A), total=1, token="t1"), page(study(B), token="t2"), page(study(C))))
    scenario("page: repeated token", "registry_search", {"condition": "x"},
             reg=scripted(VERSION, page(study(A), total=3, token="t1"), page(study(B), token="t1")))
    scenario("page: token repeated later", "registry_search", {"condition": "x"},
             reg=scripted(VERSION, page(study(A), total=3, token="t1"), page(study(B), token="t2"),
                          page(study(C), token="t1")))
    scenario("page: numeric tokens", "registry_search", {"condition": "x"},
             reg=scripted(VERSION, page(study(A), total=3, token=5), page(study(B), token=6), page(study(C))))
    scenario("page: numeric token repeated", "registry_search", {"condition": "x"},
             reg=scripted(VERSION, page(study(A), total=3, token=5), page(study(B), token=5)))
    scenario("page: token with odd characters", "registry_search", {"condition": "x"},
             reg=scripted(VERSION, page(study(A), total=2, token="a b&c=d/e+é"), page(study(B))))
    scenario("page: token true", "registry_search", {"condition": "x"},
             reg=scripted(VERSION, page(study(A), total=2, token=True), page(study(B))))
    scenario("page: token empty text", "registry_search", {"condition": "x"},
             reg=scripted(VERSION, page(study(A), total=2, token="")))
    scenario("page: token a list", "registry_search", {"condition": "x"},
             reg=scripted(VERSION, page(study(A), total=2, token=["a"])))
    scenario("page: token an object", "registry_search", {"condition": "x"},
             reg=scripted(VERSION, page(study(A), total=2, token={"a": 1})))
    scenario("page: malformed record on page two", "registry_search", {"condition": "x"},
             reg=scripted(VERSION, page(study(A), total=2, token="t"), page(study("bad"))))
    scenario("page: total only on the first page counts", "registry_search", {"condition": "x"},
             reg=scripted(VERSION, page(study(A), total=2, token="t"), page(study(B), total=99)))
    # the version reply
    for label, version in {"empty timestamp": {"dataTimestamp": ""}, "no timestamp": {}, "null timestamp": {"dataTimestamp": None},
                           "number timestamp": {"dataTimestamp": 123}, "list timestamp": {"dataTimestamp": ["a"]},
                           "true timestamp": {"dataTimestamp": True}, "odd timestamp": {"dataTimestamp": "2026 <b>&"},
                           "zero timestamp": {"dataTimestamp": 0}}.items():
        scenario(f"version: {label}", "registry_search", {"condition": "x"}, reg=scripted(version, page(study(A), total=1)))
    # replies that are not data
    for label, body in {"html": b"<html>busy</html>", "empty": b"", "list": b"[]", "text": b'"x"', "null": b"null",
                        "number": b"5", "not utf-8": b"\xff\xfe{}", "bom": "﻿{}".encode("utf-8"),
                        "truncated": b'{"studies": [', "trailing text": b'{"a": 1} x', "single quotes": b"{'a': 1}",
                        "control character": b'{"a": "x\ny"}', "duplicate keys": b'{"dataTimestamp": "a", "dataTimestamp": "b"}',
                        "whitespace around": b' \n\t{"dataTimestamp": "t"}\r\n '}.items():
        scenario(f"reply: {label} as the version", "registry_search", {"condition": "x"}, reg=scripted(body, page(study(A), total=1)))
        scenario(f"reply: {label} as the page", "registry_search", {"condition": "x"}, reg=scripted(VERSION, body))
    scenario("reply: larger than the size limit", "registry_search", {"condition": "x"},
             reg=scripted(b"x" * (registry.MAX_BYTES + 1)))
    # failures
    ok = reg_fake(s3)
    scenario("http 429 then ok", "registry_search", {"condition": "x"}, reg=flaky_reg(ok, [http_error(429)]))
    scenario("http 500, 503 then ok", "registry_search", {"condition": "x"}, reg=flaky_reg(ok, [http_error(500), http_error(503)]))
    scenario("http 500 three times", "registry_search", {"condition": "x"}, reg=flaky_reg(ok, [http_error(500)] * 3))
    scenario("http 429 three times", "registry_search", {"condition": "x"}, reg=flaky_reg(ok, [http_error(429)] * 3))
    for code in (400, 401, 403, 404, 301, 304, 418, 499):
        scenario(f"http {code} at once", "registry_search", {"condition": "x"}, reg=flaky_reg(ok, [http_error(code)]))
    scenario("http 400 on the second request", "registry_search", {"condition": "x"}, reg=reg_after(ok, 1, http_error(400)))
    scenario("http 500 on the third request", "registry_search", {"condition": "x"},
             reg=reg_after(reg_fake(s3, size=2), 2, http_error(500)))
    scenario("timeout then ok", "registry_search", {"condition": "x"}, reg=flaky_reg(ok, [TimeoutError("timed out")]))
    scenario("url error three times", "registry_search", {"condition": "x"}, reg=flaky_reg(ok, [url_error()] * 3))
    scenario("mixed failures then ok", "registry_search", {"condition": "x"},
             reg=flaky_reg(ok, [url_error(), http_error(503)]))
    scenario("mixed failures, last is network", "registry_search", {"condition": "x"},
             reg=flaky_reg(ok, [http_error(503), http_error(429), TimeoutError("slow")]))
    scenario("connection reset", "registry_search", {"condition": "x"},
             reg=flaky_reg(ok, [ConnectionResetError(10054, "reset"), http.client.RemoteDisconnected("gone")]))
    scenario("incomplete read", "registry_search", {"condition": "x"},
             reg=flaky_reg(ok, [http.client.IncompleteRead(b"ab", 5)] * 3))
    scenario("bad status line", "registry_search", {"condition": "x"}, reg=flaky_reg(ok, [http.client.BadStatusLine("x")] * 3))
    scenario("os error with no message", "registry_search", {"condition": "x"}, reg=flaky_reg(ok, [OSError()] * 3))
    scenario("a fault the client does not handle", "registry_search", {"condition": "x"},
             reg=flaky_reg(ok, [RuntimeError("boom")]))
    scenario("value error from the transport", "registry_search", {"condition": "x"},
             reg=flaky_reg(ok, [ValueError("odd")]))
    scenario("retries 1", "registry_search", {"condition": "x"}, reg=flaky_reg(ok, [http_error(500)]), ropts={"retries": 1})
    scenario("retries 5 all fail", "registry_search", {"condition": "x"}, reg=flaky_reg(ok, [http_error(500)] * 9),
             ropts={"retries": 5})
    scenario("retries 5 succeed last", "registry_search", {"condition": "x"}, reg=flaky_reg(ok, [http_error(500)] * 4),
             ropts={"retries": 5})
    scenario("delay 2", "registry_search", {"condition": "x"}, reg=reg_fake(s3, size=2), ropts={"delay": 2.0})
    scenario("delay 0", "registry_search", {"condition": "x"}, reg=flaky_reg(ok, [http_error(502)]),
             ropts={"delay": 0.0})


def trial_args(trials):
    return jsonable(trials)


def T(*args, **kwargs):
    """A trial as the registry client reduces it."""
    return registry._trial(study(*args, **kwargs))


def raw_trial(nct, references):
    """A reduced trial whose references are not filtered (what studies.link is handed directly)."""
    trial = T(nct)
    trial["references"] = [list(r) for r in references]
    return trial


def build_link_scenarios():
    A, B, C = "NCT00000001", "NCT00000002", "NCT00000003"
    q = "(asthma[tiab])"
    pub = lambda **kw: hybrid(inner=no_pubmed, **kw)  # noqa: E731
    base = [T(A, [("1", "DERIVED"), ("2", "BACKGROUND")]), T(B, [("4", "RESULT")], results=True),
            T(C, [("5", "BACKGROUND")])]
    carries = {"3": [B], "5": ["NCT09999999"], "1": [A]}
    in_set = {"1", "5"}
    in_fixed = lambda query, p: p in in_set  # noqa: E731
    scenario("link: the unit-test world", "link", {"query": "S", "trials": base},
             pubmed=pub(carries=carries, named=["1", "5"], in_search=in_fixed))
    scenario("link: nothing linked", "link", {"query": q, "trials": base[2:]}, pubmed=pub(in_search=in_fixed))
    scenario("link: no trials", "link", {"query": q, "trials": []}, pubmed=pub(named=["1"], carries={"1": ["NCT00000009"]}, in_search=in_fixed))
    scenario("link: named papers beyond the limit", "link", {"query": q, "trials": base, "named_limit": 2},
             pubmed=pub(carries={str(n): [f"NCT9{n:07d}"] for n in range(1, 8)}, named=[str(n) for n in range(1, 8)],
                        in_search=in_fixed))
    scenario("link: named papers many for one trial", "link", {"query": q, "trials": base},
             pubmed=pub(carries={str(n): ["NCT09999999"] for n in range(1, 9)}, named=[str(n) for n in range(1, 9)],
                        in_search=lambda query, p: True))
    scenario("link: named total larger than read", "link", {"query": q, "trials": base},
             pubmed=pub(carries={"5": ["NCT09999999"]}, named=["5"], named_count=900, in_search=in_fixed))
    scenario("link: all papers retrieved", "link", {"query": q, "trials": base},
             pubmed=pub(carries={"3": [B], "1": [A]}, named=[], in_search=lambda query, p: True))
    scenario("link: no paper retrieved", "link", {"query": q, "trials": base},
             pubmed=pub(carries={"3": [B], "1": [A]}, named=[], in_search=lambda query, p: False))
    scenario("link: result paper missed, other retrieved", "link", {"query": q, "trials": [
        T(A, [("1", "RESULT"), ("2", "DERIVED")])]}, pubmed=pub(in_search=lambda query, p: p == "2"))
    scenario("link: result paper retrieved", "link", {"query": q, "trials": [
        T(A, [("1", "RESULT"), ("2", "DERIVED")])]}, pubmed=pub(in_search=lambda query, p: p == "1"))
    scenario("link: evidence from both sources", "link", {"query": q, "trials": [
        T(A, [("1", "RESULT"), ("2", "DERIVED"), ("3", "RESULT")])]},
        pubmed=pub(carries={"1": [A], "2": [A], "4": [A]}, in_search=lambda query, p: p in ("2", "4")))
    scenario("link: order by retrieved, evidence and number", "link", {"query": q, "trials": [
        T(A, [(str(n), "DERIVED") for n in (10, 9, 100, 8, 20)])]},
        pubmed=pub(carries={"9": [A], "20": [A], "8": [A]}, in_search=lambda query, p: p in ("8", "100", "20")))
    scenario("link: a number in three trials", "link", {"query": q, "trials": base},
             pubmed=pub(carries={"1": [A, B, C], "2": [B]}, in_search=lambda query, p: p == "2"))
    scenario("link: lower case number on the paper", "link", {"query": q, "trials": base[:1]},
             pubmed=pub(carries={"3": [A], "6": [A]}, in_search=in_fixed))
    scenario("link: 250 trials in three batches", "link",
             {"query": q, "trials": [T(f"NCT{n:08d}", [(str(n % 40 + 1), "DERIVED")]) for n in range(1, 251)]},
             pubmed=pub(carries={str(n): [f"NCT{n * 3:08d}"] for n in range(1, 60)}, named=["1"],
                        in_search=rate_in("b", 50)))
    scenario("link: exactly one batch of 100", "link",
             {"query": q, "trials": [T(f"NCT{n:08d}") for n in range(1, 101)]}, pubmed=pub(carries={"2": ["NCT00000005"]},
                                                                                           in_search=in_fixed))
    scenario("link: too many papers carry the numbers", "link", {"query": q, "trials": base}, pubmed=pub(carries={"3": [B]}, si_extra=4, in_search=in_fixed))
    scenario("link: a search that fails", "link", {"query": q, "trials": base}, pubmed=pub(si_fail="http500", in_search=in_fixed))
    scenario("link: a search answered with a page", "link", {"query": q, "trials": base}, pubmed=pub(si_fail="html", in_search=in_fixed))
    scenario("link: records that fail to read", "link", {"query": q, "trials": base}, pubmed=pub(carries={"3": [B]}, xml_body=b"<html>", in_search=in_fixed))
    scenario("link: records with an error element", "link", {"query": q, "trials": base},
             pubmed=pub(carries={"3": [B]}, xml_body=b"<PubmedArticleSet><ERROR>x</ERROR></PubmedArticleSet>", in_search=in_fixed))
    scenario("link: records missing from the reply", "link", {"query": q, "trials": base},
             pubmed=pub(carries={"3": [B], "1": [A]}, missing={"3"}, in_search=in_fixed))
    scenario("link: budget runs out", "link", {"query": q, "trials": base}, pubmed=pub(carries={"3": [B]}, in_search=in_fixed),
             popts={"budget": 2})
    scenario("link: budget runs out at the first request", "link", {"query": q, "trials": base}, pubmed=pub(in_search=in_fixed),
             popts={"budget": 0})
    scenario("link: reference not a number", "link", {"query": q, "trials": [raw_trial(A, [("x1", "RESULT")])]},
             pubmed=pub(in_search=in_fixed))
    scenario("link: reference with spaces and signs", "link",
             {"query": q, "trials": [raw_trial(A, [(" 12 ", "RESULT"), ("+7", "DERIVED"), ("1_0", "DERIVED")])]},
             pubmed=pub(in_search=lambda query, p: True))
    scenario("link: arabic-digit reference", "link", {"query": q, "trials": [raw_trial(A, [("٣", "RESULT")])]},
             pubmed=pub(in_search=lambda query, p: True))
    # the world generator, with PubMed retrieving various shares of the papers
    for k, rate in enumerate((0, 25, 50, 75, 100)):
        trials, carry, named = world(f"w{k}", 24)
        trials = [registry._trial(t) for t in trials]
        scenario(f"link: generated world, {rate}% retrieved", "link", {"query": "(a OR b)", "trials": trials},
                 pubmed=pub(carries=carry, named=named, in_search=rate_in(f"w{k}", rate)))
    trials, carry, named = world("rendered", 14)
    trials = [registry._trial(t) for t in trials]
    found = {"sent": {"query.cond": "x"}, "data_timestamp": STAMP, "total": 14, "trials": trials}
    scenario("link and render: 14 trials", "link_render", {"query": "(a OR b)", "found": found},
             pubmed=pub(carries=carry, named=named, in_search=rate_in("rendered", 50)))
    found["total"] = 4000
    scenario("link and render: incomplete", "link_render", {"query": "(a OR b)", "found": found},
             pubmed=pub(carries=carry, named=named, named_count=999, in_search=rate_in("rendered", 50)))
    many = [T("NCT00000001", [(str(n), "DERIVED") for n in range(1, 12)], results=True, title="Many papers")]
    scenario("link and render: more than six papers", "link_render",
             {"query": "q", "found": {"sent": {"query.term": "a & b"}, "data_timestamp": "t <1>", "total": 1, "trials": many}},
             pubmed=pub(carries={str(n): ["NCT00000001"] for n in range(1, 4)}, in_search=lambda query, p: int(p) % 3 == 0))
    scenario("link and render: no trials", "link_render",
             {"query": "q", "found": {"sent": {"query.term": "a"}, "data_timestamp": STAMP, "total": 0, "trials": []}},
             pubmed=pub(named=[], in_search=in_fixed))
    scenario("link and render: others named by six papers", "link_render",
             {"query": "q", "found": {"sent": {"query.cond": "a", "query.intr": "b", "query.term": "c"},
                                      "data_timestamp": STAMP, "total": 1, "trials": [T(A)]}},
             pubmed=pub(carries={str(n): ["NCT09999998", "NCT09999997"] for n in range(1, 7)}, named=[str(n) for n in range(1, 7)],
                        in_search=in_fixed))


S, K = test_xray.STRATEGY, test_xray.SEEDS


def small_world():
    A, B, C = "NCT00000001", "NCT00000002", "NCT00000003"
    trials = [study(A, [("1", "DERIVED"), ("2", "BACKGROUND")]), study(B, [("4", "RESULT")], results=True),
              study(C, [("5", "BACKGROUND")])]
    return trials, {"3": [B], "5": ["NCT09999999"], "1": [A]}, ["1", "5"]


def build_section_scenarios():
    trials, carries, named = small_world()
    pub = hybrid(inner=test_xray.fake, carries=carries, named=named)
    scenario("section: unit-test world", "section", {"query": "S", "terms": {"condition": "asthma"}},
             pubmed=hybrid(inner=no_pubmed, carries=carries, named=named, in_search=lambda q, p: p in ("1", "5")),
             reg=reg_fake(trials))
    for label, limit in (("a date limit", ["2010", "2012"]), ("a date limit with markup", ["<2010>", "&2012"])):
        scenario(f"section: {label}", "section", {"query": "S", "terms": {"condition": "asthma"}, "limit": limit},
                 pubmed=hybrid(inner=no_pubmed, carries=carries, named=named, in_search=lambda q, p: p in ("1", "5")),
                 reg=reg_fake(trials))
    scenario("section: no words", "section", {"query": "S", "terms": {"condition": " "}}, pubmed=no_pubmed)
    scenario("section: registry says no (400)", "section", {"query": "S", "terms": {"condition": "a(b"}},
             reg=flaky_reg(reg_fake(trials), [http_error(400)]))
    scenario("section: registry down", "section", {"query": "S", "terms": {"other": "x <b>"}},
             reg=flaky_reg(reg_fake(trials), [http_error(503)] * 3))
    scenario("section: registry sends a page", "section", {"query": "S", "terms": {"other": "x"}},
             reg=scripted(b"<html>"))
    scenario("section: registry reports more than it sends", "section", {"query": "S", "terms": {"other": "x"}},
             reg=reg_fake(trials[:1], total=3), pubmed=hybrid(inner=no_pubmed, carries=carries, named=named,
                                                              in_search=lambda q, p: True))
    scenario("section: registry fault is not caught", "section", {"query": "S", "terms": {"other": "x"}},
             reg=scripted(RuntimeError("boom")))
    scenario("section: linking fails, trials listed", "section", {"query": "S", "terms": {"condition": "asthma"}},
             pubmed=hybrid(inner=no_pubmed, si_fail="http500"), reg=reg_fake(trials))
    scenario("section: linking fails with markup in titles", "section", {"query": "S", "terms": {"condition": "asthma"}},
             pubmed=hybrid(inner=no_pubmed, si_fail="html"),
             reg=reg_fake([study("NCT00000001", title="<b>x</b> & y"), study("NCT00000002", title="")], total=9))
    scenario("section: linking runs out of budget", "section", {"query": "S", "terms": {"condition": "asthma"}},
             pubmed=hybrid(inner=no_pubmed, carries=carries, named=named, in_search=lambda q, p: True),
             reg=reg_fake(trials), popts={"budget": 3})
    scenario("section: none found", "section", {"query": "S", "terms": {"condition": "zzz"}},
             pubmed=hybrid(inner=no_pubmed, named=[]), reg=reg_fake([]))
    for k in range(6):
        ts, car, nam = world(f"sec{k}", 5 + 7 * k)
        scenario(f"section: generated {k}", "section", {"query": f"(q{k})", "terms": {"condition": "c", "other": f"o{k}"}},
                 pubmed=hybrid(inner=no_pubmed, carries=car, named=nam, in_search=rate_in(f"sec{k}", 20 * k)),
                 reg=reg_fake(ts))


def build_run_scenarios():
    trials, carries, named = small_world()
    typed = "\n".join(f"{n}. {line}" for n, line in enumerate(S, 1))
    pub = lambda **kw: hybrid(inner=test_xray.fake, carries=carries, named=named, **kw)  # noqa: E731
    for label, terms_ in (("condition", {"condition": "asthma", "intervention": "", "other": ""}),
                          ("all three", {"condition": "asthma", "intervention": "salbutamol", "other": "children OR x"}),
                          ("markup", {"condition": "<b>\"a\" 'b' &", "intervention": "", "other": ""}),
                          ("line breaks", {"condition": "a\nb", "intervention": "", "other": ""})):
        scenario(f"run_view: {label}", "run_view", {"lines": S, "known": K, "terms": terms_, "typed": typed},
                 pubmed=pub(), reg=reg_fake(trials))
    scenario("run_view: counts and no known studies", "run_view",
             {"lines": S, "known": [], "terms": {"condition": "x"}, "line_counts": True}, pubmed=pub(), reg=reg_fake(trials))
    scenario("run_view: no words never asks the registry", "run_view",
             {"lines": S, "known": K, "terms": {"condition": " ", "intervention": "\t", "other": ""}}, pubmed=pub())
    scenario("run_view: registry down, PubMed fine", "run_view",
             {"lines": S, "known": K, "terms": {"condition": "x"}}, pubmed=pub(), reg=flaky_reg(reg_fake(trials), [http_error(500)] * 3))
    scenario("run_view: registry refuses", "run_view", {"lines": S, "known": K, "terms": {"other": "x"}},
             pubmed=pub(), reg=flaky_reg(reg_fake(trials), [http_error(400)]))
    scenario("run_view: registry sends nonsense", "run_view", {"lines": S, "known": K, "terms": {"other": "x"}},
             pubmed=pub(), reg=scripted(b"nonsense"))
    scenario("run_view: registry fault not caught is asked twice", "run_view",
             {"lines": S, "known": K, "terms": {"other": "x"}}, pubmed=pub(),
             reg=flaky_reg(reg_fake(trials), [RuntimeError("boom")]))
    scenario("run_view: linking fails", "run_view", {"lines": S, "known": K, "terms": {"condition": "x"}},
             pubmed=hybrid(inner=test_xray.fake, si_fail="timeout"), reg=reg_fake(trials))
    scenario("run_view: PubMed down, registry asked anyway", "run_view", {"lines": S, "known": K, "terms": {"condition": "x"}},
             pubmed=failing("http500"), reg=reg_fake(trials))
    scenario("run_view: PubMed down at the listing", "run_view", {"lines": S, "known": K, "terms": {"condition": "x"}},
             pubmed=g2.after(pub(), 11, "http500"), reg=reg_fake(trials))
    scenario("run_view: PubMed fails once linking starts", "run_view", {"lines": S, "known": K, "terms": {"condition": "x"}},
             pubmed=g2.after(pub(), 13, "timeout"), reg=reg_fake(trials))
    scenario("run_view: tiny PubMed budget", "run_view", {"lines": S, "known": K, "terms": {"condition": "x"}},
             pubmed=pub(), reg=reg_fake(trials), popts={"budget": 14})
    scenario("run_view: many trials, 650 reported", "run_view", {"lines": S, "known": K, "terms": {"condition": "x"}},
             pubmed=hybrid(inner=test_xray.fake, carries=carries, named=named),
             reg=reg_fake([study(f"NCT{n:08d}", [(str(n % 5 + 1), "DERIVED")]) for n in range(1, 651)]))
    ts, car, nam = world("runw", 30, universe=5)
    scenario("run_view: generated world, test corpus", "run_view", {"lines": S, "known": K, "terms": {"other": "a OR b"}},
             pubmed=hybrid(inner=test_xray.fake, carries=car, named=nam), reg=reg_fake(ts))
    scenario("run_view: date limit", "run_view",
             {"lines": ["asthma.ti.", "limit 1 to yr=2010-2012"], "known": ["1", "2", "3"], "terms": {"condition": "asthma"}},
             pubmed=hybrid(inner=synth("date"), carries=carries, named=named), reg=reg_fake(trials))
    dev = json.loads((ROOT / "data" / "benchmark" / "clef2019-intervention-dev.json").read_text(encoding="utf-8"))["topics"]
    for i, topic in enumerate(dev[:5]):
        lines = topic["query_lines"]
        if not web.translation(lines)[-1]["query"]:
            continue
        ts, car, nam = world(f"dev{i}", 12 + i)
        scenario(f"run_view: development strategy {i}", "run_view",
                 {"lines": lines, "known": g2.pmids_for(("d", i), n=8, outside=1), "terms": {"condition": "x", "intervention": f"drug {i}"},
                  "line_counts": i % 2 == 1},
                 pubmed=hybrid(inner=synth(f"d{i}"), carries=car, named=nam, in_search=None), reg=reg_fake(ts))
    # the page-level flow
    for label, text, known, terms_, reg_ in [
            ("typed numbered", typed, "\n".join(K), {"other": "children"}, reg_fake(trials)),
            ("counts and carriage returns", typed, "PMID: 1\n2,\n3;", {"condition": "\r\nasthma\r\n", "other": "\r\n"}, reg_fake(trials)),
            ("boxes missing", typed, "1", {}, None),
            ("only unknown boxes", typed, "1", {"nope": "x"}, None),
            ("bad pmid", typed, "abc", {"other": "x"}, reg_fake(trials)),
            ("empty strategy", "  \n", "", {"other": "x"}, reg_fake(trials)),
            ("refused strategy shows the preview", "1 asthma.ti.\n2 1 and 9", "1", {"condition": "a & <b>", "other": "x \"y\""}, None),
            ("untranslatable and no boxes", "1 asthma.ti.\n2 1 and 9", "1", {}, None),
            ("bad numbers", "1 asthma.ti.\n3 wheeze.ti.", "", {"intervention": "x"}, None)]:
        scenario(f"app run: {label}", "app_run", {"text": text, "known": known, "terms": terms_, "counts": "counts" in label},
                 pubmed=pub(), reg=reg_)
    scenario("app run: registry down", "app_run", {"text": typed, "known": "1", "terms": {"other": "x"}},
             pubmed=pub(), reg=flaky_reg(reg_fake(trials), [http_error(500)] * 3))
    scenario("app run: PubMed down", "app_run", {"text": typed, "known": "1", "terms": {"other": "x"}},
             pubmed=failing("http500"), reg=reg_fake(trials))
    scenario("app run: PubMed sends a page", "app_run", {"text": typed, "known": "1", "terms": {"other": "x"}},
             pubmed=failing("html"), reg=reg_fake(trials))
    scenario("app run: registry overflow", "app_run", {"text": typed, "known": "1", "terms": {"other": "x"}},
             pubmed=pub(), reg=scripted(VERSION, b'{"studies": [], "totalCount": 1e999}'))
    scenario("app run: registry token unhashable", "app_run", {"text": typed, "known": "1", "terms": {"other": "x"}},
             pubmed=pub(), reg=scripted(VERSION, page(study("NCT00000001"), total=2, token=["a"]),
                                        VERSION, page(study("NCT00000001"), total=2, token=["a"])))


# ---- pure cases ----------------------------------------------------------------------------
TEXTS = [
    "", " ", None, "asthma", "heart failure", "sacubitril \"heart failure\" OR entresto", "a OR b", "a OR b OR c OR d OR e OR f",
    "OR", "OR a", "a OR", "a OR OR b", "\"a b\" OR \"c d\"", "\"unclosed", "a \"b\" c", "\"\"", "\" \"", "a \"\" b",
    "(a OR b)", "a (b)", ")", "a NOT b", "NOT", "not a", "a AND b", "a and b", "AND", "AND a AND", "a AND OR b",
    "a, b; c", ",a;", "a,OR,b", "a OR,b", "“smart quotes” OR “x”", "“unclosed",
    "café ☃ \U0001d518", "x" * 300, "x" * 301, "é" * 300, "\U0001d518" * 300, "\U0001d518" * 301,
    "a " * 150, "a b c d e f g h i j k l", "a b c d e f g h i j k l m", " ".join("w%d" % n for n in range(13)),
    "a\tb\nc", "a b", "a　b OR c", "a b", "a​b", "OR a", "a OR b", "aOR b", "a ORb", "a OR​ b",
    "\"a  b\"", "\"  a   b  \"", "\"a\nb\"", "x\"y\"z", "x\"y z\"w", "\"a\"\"b\"", "a OR \"b\" OR c d",
    "or", "Or", "a or b", "\"OR\"", "\"NOT\" a", "a \"AND\"", "'single' quotes", "a/b", "a-b", "a+b", "a*", "a[tiab]",
    "{braces}", "a:b", "a=b", "<b>", "a & b", "\\", "\"a\\\"b\"", "\u0000", "a\u0000b", "1", "NCT00000001", "a,", ",", ";", ",;",
    "a OR b AND c OR d e", "\"a b\" c OR d \"e f\" g", "x OR y OR z OR w OR v", "x OR y OR z OR w OR v OR u",
]
BOXES = [  # condition, intervention, other
    ("", "", ""), ("asthma", "", ""), ("", "salbutamol", ""), ("", "", "children"), ("heart failure", "sacubitril valsartan", "randomised"),
    ("a OR b", "c OR d", "e OR f"), ("a OR b", "c OR d", "e OR f OR g"), ("a OR b OR c", "d", ""), ("a OR b OR c OR d OR e", "", ""),
    ("a OR b OR c OR d OR e OR f", "", ""), ("\"x y\" OR z", "", "\"p q\" r"), ("a, b; c", "d, e", "f, g"), ("a b", "c d", "e f"),
    ("(a)", "", ""), ("", "(b)", ""), ("", "", "(c)"), ("a NOT b", "", ""), ("", "x NOT y", ""), ("\"open", "", ""), ("", "\"open", ""),
    ("OR", "", ""), (" ", " ", " "), (None, None, None), ("café", "☃", "\U0001d518"), ("x" * 301, "", ""), ("", "", "y" * 301),
    ("a OR b", "", "c d"), ("a OR b", "c OR d", ""), ("a OR b", "c OR d", "e OR f OR g OR h"), ("a", "b", "c OR d OR e OR f OR g OR h"),
    ("\"a b\"", "\"c d\"", "\"e f\""), ("a  b", "c\t d", "e\n f"), ("a OR b", "x", "y OR z"), ("a OR b OR c", "d OR e", ""),
]


def terms_cases():
    out = []
    for text in TEXTS:
        for phrase in (False, True):
            out.append({"fn": "parse", "args": [text, phrase], "result": capture(lambda: terms.parse(text, phrase))})
    for boxes in BOXES:
        result = capture(lambda: terms.expand(*boxes))
        entry = {"fn": "expand", "args": list(boxes), "result": result}
        if "ok" in result:
            expanded = terms.expand(*boxes)
            entry["anded"] = [terms.anded(a) for a in expanded]
            entry["quoted"] = [terms.quoted(a["condition"] + a["rest"]) for a in expanded]
        out.append(entry)
    one = {"trials": [{"id": "A"}, {"id": "B"}], "total": 2, "sent": {"query.term": "x"}, "data_timestamp": "2026-01-01"}
    two = {"trials": [{"id": "B"}, {"id": "C"}], "total": 9, "sent": {"query.term": "y"}, "data_timestamp": "2026-03-01"}
    three = {"trials": [], "total": 0, "sent": {}, "data_timestamp": "2025-12-31"}
    uni = {"trials": [{"id": "\U0001d518"}], "total": 1, "sent": {}, "data_timestamp": "ﬁ"}
    uni2 = {"trials": [], "total": 0, "sent": {}, "data_timestamp": "￮"}
    for replies in ([one], [one, two], [two, one], [one, two, three], [three, three], [one, uni, uni2], [uni2, uni], []):
        out.append({"fn": "combine", "args": [replies], "result": capture(lambda: terms.combine(replies))})
    return out


TERMS_FOR_FORMS = [
    {}, {"condition": "", "intervention": "", "other": ""}, {"condition": "asthma"}, {"other": "sacubitril \"heart failure\" OR entresto"},
    {"condition": "a", "intervention": "b", "other": "c"}, {"other": "salbutamol' x"}, {"other": "<b>&\"'"}, {"condition": " \t "},
    {"condition": "a\nb", "other": "line1\r\nline2"}, {"intervention": "☃ é \U0001d518"}, {"other": "a | b"},
    {"other": "x", "condition": "y"}, {"other": "  padded  ", "condition": "\n\n"}, {"other": None, "condition": "z"},
    {"condition": "a" * 500, "other": "b" * 600}, {"other": "</textarea><script>x</script>"}, {"intervention": "0"}, {"extra": "kept", "other": "o"},
]


def pure_cases():
    cases = {"terms": terms_cases()}
    cases["register_preview"] = [{"terms": t, "html": web.register_preview(t)} for t in TERMS_FOR_FORMS] + \
        [{"terms": None, "html": web.register_preview(None)}]
    cases["edit_form"] = []
    for t in TERMS_FOR_FORMS + [None]:
        for typed, known, counts, words in (("1 asthma.ti.", ["1", "2"], False, ""), ("</textarea> & \"q\" 'a'", [], True, "words <b>"),
                                            ("", [], False, "")):
            cases["edit_form"].append({"args": [typed, known, t, words, counts],
                                       "html": web.edit_form(typed, known, t, words, counts)})
    texts = ["1 asthma.ti.\n2 wheeze.ti.\n3 1 or 2", "asthma.ti. (12)\nwheeze.ti. (3)\n1 or 2 (15)", "1 asthma.ti.\n2 1 and 9",
             "", "  \n", "1 asthma.ti.\n[a note]\n2 wheeze.ti.\n3 1 or 2", "exp Asthma/\nasthma*.ti,ab.\n1 or 2", "a" * 20001,
             "\n".join(["asthma.ti."] * 401)]
    cases["translate"] = []
    for text in texts:
        for t in TERMS_FOR_FORMS:
            if any(v is None for v in t.values()):
                continue  # web.post never makes one
            boxes = clean(t)
            cases["translate"].append({"text": text, "terms": t, "result": app_flow(
                lambda: {"status": 200, "html": app_checked3(text, g2.app_read(text), boxes)})})
    # the trial page from hand-made inputs
    cases["render"] = render_cases()
    cases["receipt"] = receipt_cases()
    return cases


def render_cases():
    out = []
    A, B = "NCT00000001", "NCT00000002"

    def trial(nct, **kw):
        t = {"nct": nct, "title": f"T {nct}", "status": "COMPLETED", "completion": "2020-01", "type": "INTERVENTIONAL",
             "allocation": "RANDOMIZED", "enrolment": 10, "enrolment_type": "ACTUAL", "has_results": False, "references": [],
             "papers": []}
        t.update(kw)
        return t

    def paper(pmid, retrieved, *evidence):
        return {"pmid": pmid, "evidence": sorted(evidence), "retrieved": retrieved}
    ev = studies.EVIDENCE
    papers = {str(n): {"title": f"P{n} <i>&</i>", "year": str(2000 + n), "mesh": [], "ncts": [], "registry_ids": [], "dois": []}
              for n in range(1, 12)}
    papers["3"]["title"] = ""
    papers["4"]["year"] = ""
    del papers["5"]
    groups = {
        "retrieved": [trial(A, papers=[paper("1", True, ev["RESULT"], studies.CARRIED), paper("2", False, ev["DERIVED"])],
                            has_results=True)],
        "not_retrieved": [trial(B, status="NOT_YET_RECRUITING", type="OBSERVATIONAL", allocation="NON_RANDOMIZED", enrolment=None,
                                completion="", papers=[paper(str(n), n % 2 == 0, ev["DERIVED"]) for n in range(1, 10)]),
                          trial("NCT00000003", enrolment=0, enrolment_type="", title="", papers=[paper("5", False, ev["RESULT"])]),
                          trial("NCT00000004", enrolment="40 <b>", enrolment_type="ESTIMATED_X", status="", type="",
                                papers=[paper("3", True, studies.CARRIED), paper("4", False, studies.CARRIED)])],
        "no_paper": [trial("NCT00000005", title="Q & \"A\" 'x'", enrolment=[1, "a"], allocation="RANDOMIZED"),
                     trial("NCT00000006", enrolment=True, title="Éé")]}
    others = {"NCT09999999": ["6", "7"], "NCT09999990": [str(n) for n in range(1, 9)], "NCT00000010": ["1"]}
    for label, found_total, named in (("complete", 6, (3, 3)), ("incomplete", 1234, (3, 3)), ("named partly read", 6, (400, 5000)),
                                      ("nothing named", 6, (0, 0)), ("named 1", 6, (1, 1))):
        linked = {"groups": groups, "papers": papers, "other_trials": others if named[1] else {}, "named_total": named[1],
                  "named_read": named[0] if named[1] else 0}
        found = {"sent": {"query.cond": "a & b", "query.intr": "c", "query.term": "<d>"}, "data_timestamp": "2026-11-27T10:00:05 <x>",
                 "total": found_total, "trials": [t for g in groups.values() for t in g]}
        out.append({"label": label, "found": found, "linked": linked,
                    "html": studies_view.render(found, linked)})
    empty = {"groups": {"retrieved": [], "not_retrieved": [], "no_paper": []}, "papers": {}, "other_trials": {}, "named_total": 0, "named_read": 0}
    out.append({"label": "empty", "found": {"sent": {}, "data_timestamp": "", "total": 0, "trials": []}, "linked": empty,
                "html": studies_view.render({"sent": {}, "data_timestamp": "", "total": 0, "trials": []}, empty)})
    return out


def receipt_cases():
    out = []
    search = {"query": "asthma[tiab]", "records": 12, "requests": 9, "run_at": "2026-12-03 14:05 UTC",
              "receipt": {"x": 1}}
    found = {"sent": {"query.cond": "caries", "query.term": "x <y>"}, "data_timestamp": STAMP, "total": 700,
             "trials": [study("NCT00000001")] * 3}
    for label, kw in (("no registry", {}), ("found", {"ctgov": found}), ("asked and failed", {"asked": True}),
                      ("asked and failed with a reason", {"asked": True, "ctgov_error": "the registry refused"}),
                      ("found and asked", {"ctgov": found, "asked": True}), ("with words", {"ctgov": found, "words": " heart <b> "}),
                      ("found no trials", {"ctgov": {"sent": {"query.term": "x"}, "data_timestamp": "t", "total": 0, "trials": []}})):
        made = receipt.build(search=dict(search), **kw)
        out.append({"label": label, "args": jsonable({"search": search, **kw}), "built": jsonable(made),
                    "html": receipt.card(made)})
    return out


def main():
    build_registry_scenarios()
    build_link_scenarios()
    build_section_scenarios()
    build_run_scenarios()
    data = {"_note": NOTE, "clock": {"now": g2.FIXED_NOW.isoformat(), "today": g2.FIXED_TODAY}}
    data["pure"] = pure_cases()
    data["scenarios"] = SCENARIOS
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    ok = sum("ok" in s["outcome"] for s in SCENARIOS)
    requests = sum(len(s["pubmed"]["requests"]) + len(s["registry"]["requests"]) for s in SCENARIOS)
    print(f"{len(data['pure']['terms'])} terms cases, {len(SCENARIOS)} scenarios ({ok} ok, {len(SCENARIOS) - ok} errors), "
          f"{requests} recorded requests, {OUT.stat().st_size / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
