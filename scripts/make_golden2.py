"""Record what the Python PubMed layer does, for the JavaScript port (stage 2).

Two oracles go in js/golden/golden2.json:

1. Views: web.translation_view, counts_note, left_out_card, download_card, lint, the
   page-level translate flow, and stats (exact_interval, needed_without_a_miss, digest,
   spread, hold_back), eutils.off_peak.
2. Record and replay: full scenarios (xray + report, headings.search, export, run_view, the
   page-level run/export flows, direct client calls, error paths) run against fake PubMeds
   whose every (endpoint, params) -> reply (or failure) is recorded. The JavaScript test
   replays those replies in the same order and must produce equal results and string-identical
   HTML, with the same requests and the same sleeps.

The corpus is js/golden/golden.json and the saved development strategies; the sealed and
held-out sets are NOT used. The clock is fixed (see FIXED_NOW).

    python scripts/make_golden2.py            writes js/golden/golden2.json
"""
import dataclasses
import datetime as real_dt
import hashlib
import http.client
import json
import re
import sys
import types
import urllib.error
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tests"), str(ROOT / "scripts")]

from allsearch import (eutils, export, headings, inputs, lint, ovid, pubmed, receipt,  # noqa: E402
                       report, stats, web, xray)
import test_export  # noqa: E402
import test_headings  # noqa: E402
import test_xray  # noqa: E402

NOTE = "sentinel:skip-file generated test data (a scanner reads the text 'Pids:' + backslash-n as a path); see the script that writes this file"
OUT = ROOT / "js" / "golden" / "golden2.json"
GOLDEN = ROOT / "js" / "golden" / "golden.json"

# ---- a fixed clock -------------------------------------------------------------------------
FIXED_NOW = real_dt.datetime(2026, 12, 3, 14, 5, 9, tzinfo=real_dt.timezone.utc)
FIXED_TODAY = "2026-12-03"


class FakeDateTime(real_dt.datetime):
    @classmethod
    def now(cls, tz=None):
        return FIXED_NOW


class FakeDate(real_dt.date):
    @classmethod
    def today(cls):
        return real_dt.date(2026, 12, 3)


FAKE_DT = types.SimpleNamespace(datetime=FakeDateTime, date=FakeDate, timezone=real_dt.timezone,
                                timedelta=real_dt.timedelta, time=real_dt.time)
xray.dt = receipt.dt = web.dt = FAKE_DT


# ---- helpers -------------------------------------------------------------------------------
def jsonable(v):
    if isinstance(v, dict):
        return {str(k): jsonable(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [jsonable(x) for x in v]
    if isinstance(v, (set, frozenset)):
        return sorted(jsonable(x) for x in v)
    if isinstance(v, (str, int, float, bool)) or v is None:
        return v
    if dataclasses.is_dataclass(v):
        return {f.name: jsonable(getattr(v, f.name)) for f in dataclasses.fields(v)}
    raise TypeError(f"not recordable: {type(v)}")


def capture(fn):
    try:
        return {"ok": jsonable(fn())}
    except Exception as error:  # recorded, not hidden: the port must raise the same
        return {"error": {"type": type(error).__name__, "message": str(error)}}


def H(*parts):
    return int(hashlib.sha256("|".join(map(str, parts)).encode()).hexdigest()[:12], 16)


class Recorder:
    """Wraps a transport and logs every request with its reply or failure."""

    def __init__(self, inner):
        self.inner, self.log = inner, []

    def __call__(self, endpoint, params):
        entry = {"endpoint": endpoint, "params": jsonable(params)}
        try:
            body = self.inner(endpoint, params)
        except urllib.error.HTTPError as error:
            entry["error"] = {"kind": "http", "status": error.code}
            self.log.append(entry)
            raise
        except (OSError, TimeoutError, http.client.HTTPException) as error:
            entry["error"] = {"kind": "network", "name": type(error).__name__, "message": str(error)}
            self.log.append(entry)
            raise
        text = body.decode("utf-8") if isinstance(body, bytes) else body
        if len(text) > 1_000_000 and len(set(text)) == 1:  # a huge reply made of one character
            entry["body_fill"] = [text[0], len(text)]
        else:
            entry["body"] = text
        self.log.append(entry)
        return body


# ---- the page-level flows (what web.Pages.post does, minus the page shell) -----------------
def app_read(strategy):
    try:
        raw = inputs.strategy_lines(strategy)
    except ValueError as error:
        if not strategy.strip():
            raise ValueError("Paste your Ovid search lines in step 1 (the numbered "
                             "lines from a published review's appendix), or open Load "
                             "an example strategy.") from error
        raise
    if len(raw) > web.MAX_LINES:
        raise ValueError(f"a strategy can have at most {web.MAX_LINES} lines here")
    if any(len(line) > web.MAX_LINE_CHARS for line in raw):
        raise ValueError(f"a strategy line can have at most {web.MAX_LINE_CHARS:,} "
                         "characters here")
    return raw


def app_checked(strategy, raw):
    return (web.counts_note(inputs.counts_removed(strategy), inputs.notes_removed(strategy),
                            inputs.headers_removed(strategy))
            + web.translation_view(raw))


def app_flow(fn):
    try:
        return fn()
    except (ValueError, eutils.PubMedError, OSError) as error:
        return {"status": 200, "html": web.problem(str(error))}
    except Exception as error:
        return {"status": 500,
                "html": web.problem(f"Synthesis Search failed ({type(error).__name__}: {error})")}


def app_translate(strategy):
    def go():
        return {"status": 200, "html": app_checked(strategy, app_read(strategy))}
    return app_flow(go)


def app_run(strategy, known, client, counts):
    def go():
        raw = app_read(strategy)
        studies = inputs.pmids(known, "Known studies")
        if len(studies) > web.MAX_PMIDS:
            raise ValueError(f"at most {web.MAX_PMIDS} known studies can be given here")
        if not web.translation(raw)[-1]["query"]:
            return {"status": 200, "html": app_checked(strategy, raw)}
        terms = {name: "" for name, _ in web.REGISTRY_FIELDS}
        return {"status": 200, "html": web.run_view(raw, studies, client, terms, None, "", None,
                                                    typed=strategy, line_counts=counts)}
    return app_flow(go)


def app_export(strategy, form, client):
    def go():
        raw = app_read(strategy)
        if not web.translation(raw)[-1]["query"]:
            return {"status": 200, "html": app_checked(strategy, raw)}
        text, count = export.export(client, raw, form)
        return {"status": 200, "kind": "file", "text": text,
                "name": f"synthesis-search-pubmed-{FIXED_TODAY}-{count}-records.{export.FORMATS[form]}"}
    return app_flow(go)


# ---- calls a scenario can make -------------------------------------------------------------
def call_xray(client, a):
    result = xray.xray(a["lines"], a["seeds"], client, detail=a.get("detail", False),
                       title=a.get("title", "Search strategy"), held_out=a.get("held_out", ()),
                       reveal=a.get("reveal", False), line_counts=a.get("line_counts", False))
    return {"result": result, "html": report.render(result)}


def call_headings(client, a):
    compiler, query, count, ids, mesh = headings.search(client, ovid.parse(a["lines"]), a.get("retmax", 0))
    return {"query": query, "count": count, "ids": ids, "mesh": mesh,
            "notes": [vars(n) for n in compiler.notes], "variants": sorted(compiler.variants)}


def call_export(client, a):
    text, count = export.export(client, a["lines"], a.get("form", "nbib"))
    return {"text": text, "count": count}


def call_run_view(client, a):
    return web.run_view(a["lines"], a["known"], client, typed=a.get("typed"),
                        line_counts=a.get("line_counts", False))


def call_client(client, a):
    out = []
    for method, args in a["calls"]:
        out.append(capture(lambda: getattr(client, method)(*args)))
    return out


CALLS = {
    "xray": call_xray, "headings_search": call_headings, "export": call_export,
    "run_view": call_run_view, "client": call_client,
    "app_run": lambda c, a: app_run(a["text"], a["known"], c, a.get("counts", False)),
    "app_export": lambda c, a: app_export(a["text"], a["format"], c),
}

SCENARIOS = []


def scenario(name, fn, args, transport, opts=None):
    """Run one scenario against `transport`, recording requests, sleeps and the outcome."""
    opts = dict(opts or {})
    rec, sleeps = Recorder(transport), []
    entry = {"name": name, "call": {"fn": fn, "args": args}, "client": opts}
    holder = {}

    def go():
        kw = dict(opts)
        sequence = kw.pop("clock", None)
        if sequence:
            times = [real_dt.datetime.fromisoformat(t) for t in sequence]
            position = [0]

            def clock():
                value = times[min(position[0], len(times) - 1)]
                position[0] += 1
                return value
            kw["clock"] = clock
        holder["client"] = eutils.PubMed(transport=rec, sleep=sleeps.append, **kw)
        return CALLS[fn](holder["client"], args)

    entry["outcome"] = capture(go)
    client = holder.get("client")
    entry["requests"] = rec.log
    entry["sleeps"] = sleeps
    entry["used"] = client.used if client else None
    entry["warnings"] = jsonable([list(k) for k in client.warnings]) if client else None
    SCENARIOS.append(entry)
    return entry


# ---- fake PubMeds --------------------------------------------------------------------------
UID_ONLY = re.compile(r"\(((?:\d+\[uid\])(?: OR \d+\[uid\])*)\)")
WITH_QUERY = re.compile(r"\((.*)\) AND \(((?:\d+\[uid\])(?: OR \d+\[uid\])*)\)", re.S)


def encode_name(name):
    return str(int.from_bytes(name.encode("utf-8"), "big"))


def decode_name(ident):
    n = int(ident)
    return n.to_bytes((n.bit_length() + 7) // 8, "big").decode("utf-8")


def synth(seed="s", universe=60, rate=70, big=17):
    """A PubMed whose answers are fixed by hashes: any query gets a count and records."""
    U = [str(n) for n in range(1, universe + 1)]
    failed_once = set()

    def search(params):
        term, retmax = params["term"], params["retmax"]
        m = WITH_QUERY.fullmatch(term)
        warnings, errors = {}, {}
        if m:
            query, uids = m.group(1), re.findall(r"(\d+)\[uid\]", m.group(2))
            ids = [p for p in uids if p in U and H(seed, "m", query, p) % 100 < rate]
            count = len(ids)
        elif UID_ONLY.fullmatch(term):
            ids = [p for p in re.findall(r"(\d+)\[uid\]", term) if p in U]
            count = len(ids)
        else:
            h = H(seed, "c", term)
            if h % 23 == 0 and term not in failed_once:
                failed_once.add(term)
                return json.dumps({"esearchresult": {"ERROR": "Search Backend failed: x"}}).encode()
            if h % big == 0:
                count, ids = 12345, U[:retmax]
            elif h % 9 == 0:
                count, ids = 0, []
            else:
                count = h % 45
                ids = sorted(U, key=lambda p: H(seed, "o", term, p))[:count]
            for found in re.finditer(r'"([^"]{3,60})"\[(?:mh|mh:noexp|majr|majr:noexp)\]', term):
                if H(seed, "w", found.group(1)) % 3 == 0:
                    warnings.setdefault("quotedphrasesnotfound", []).append(found.group(0))
            words = re.findall(r"[A-Za-z]{5,}", term)
            if words and H(seed, "p", term) % 5 == 0:
                errors["phrasesnotfound"] = [words[0] + "[tiab]"]
            if H(seed, "o2", term) % 7 == 0:
                warnings["outputmessages"] = ["No items found."]
        result = {"count": str(count), "idlist": ids[:retmax]}
        if warnings:
            result["warninglist"] = warnings
        if errors:
            result["errorlist"] = errors
        return json.dumps({"esearchresult": result}).encode()

    def mesh_search(params):
        names = re.findall(r'"([^"]+)"\[MeSH Terms\]', params["term"])
        ids = []
        for n in names:
            k = H(seed, "mesh", n) % 6
            if k == 0:
                continue
            ids.append(encode_name(n))
            if k == 1:
                ids.append(encode_name(n + "|dup"))
        count = len(ids) + (30 if len(names) == 1 and H(seed, "more", names[0]) % 41 == 0 else 0)
        return json.dumps({"esearchresult": {"count": str(count), "idlist": ids}}).encode()

    def mesh_summary(params):
        asked = params["id"].split(",")
        result = {"uids": asked}
        for ident in asked:
            parts = decode_name(ident).split("|")
            name, suffix = parts[0], parts[1:]
            if not suffix or suffix == ["dup"]:
                official = name.title() + (" Agent" if H(seed, "off", name) % 2 == 0 else "")
                kids = ([encode_name(name + "|c1"), encode_name(name + "|c2")]
                        if not suffix and H(seed, "kids", name) % 3 == 0 else [])
                kind = "supplementary-record" if H(seed, "typ", name) % 13 == 0 else "descriptor"
                terms = [official, name]
            else:
                kids = [encode_name(name + "|c1|d")] if suffix == ["c1"] and H(seed, "d", name) % 2 == 0 else []
                kind, terms = "descriptor", [f"{name.title()} {'-'.join(suffix)}"]
            result[ident] = {"ds_recordtype": kind, "ds_meshterms": terms, "ds_idxlinks": [
                {"treenum": "D27.505.519.1", "children": kids},
                {"treenum": "C14.1", "children": ["999"]}]}
        return json.dumps({"result": result}).encode()

    def article(p):
        h = H(seed, "a", p)
        titles = ["Study {p} of asthma", "Study {p} <i>in vitro</i> &amp; &lt;b&gt;bold&lt;/b&gt; x",
                  "  Étude {p} — ñ  ", ""]
        title = titles[h % 4].format(p=p)
        date = ["<PubDate><Year>2015</Year></PubDate>",
                "<PubDate><MedlineDate>2016 Jan-Feb</MedlineDate></PubDate>",
                "<PubDate></PubDate>"][h % 3]
        mesh = "".join(f"<MeshHeading><DescriptorName UI='D{n}'>Heading {n} {p}</DescriptorName>"
                       f"<QualifierName>x</QualifierName></MeshHeading>" for n in range(h % 4))
        banks = ""
        if h % 4 == 0:
            banks = ("<DataBankList><DataBank><DataBankName>ClinicalTrials.gov</DataBankName>"
                     f"<AccessionNumberList><AccessionNumber> nct0000{p} </AccessionNumber>"
                     "</AccessionNumberList></DataBank><DataBank><DataBankName>ISRCTN</DataBankName>"
                     f"<AccessionNumberList><AccessionNumber>isrctn{p}</AccessionNumber>"
                     "</AccessionNumberList></DataBank></DataBankList>")
        ids = f"<ArticleId IdType='pubmed'>{p}</ArticleId>"
        if h % 3 != 1:
            ids += f"<ArticleId IdType='doi'>10.1000/Own.{p}</ArticleId>"
        eloc = f"<ELocationID EIdType='doi' ValidYN='Y'>10.2000/Loc.{p}</ELocationID>" if h % 5 == 0 else ""
        refs = ("<ReferenceList><Reference><ArticleIdList><ArticleId IdType='doi'>10.9/ref"
                "</ArticleId></ArticleIdList></Reference></ReferenceList>")
        return (f"<PubmedArticle><MedlineCitation Status='MEDLINE'><PMID Version='1'>{p}</PMID>"
                f"<Article><Journal><JournalIssue>{date}</JournalIssue></Journal>"
                f"<ArticleTitle>{title}</ArticleTitle>{eloc}</Article>"
                f"<MeshHeadingList>{mesh}</MeshHeadingList></MedlineCitation>"
                "<PubmedData><History><PubMedPubDate PubStatus='entrez'><Year>2018</Year><Month>3</Month>"
                f"<Day>7</Day></PubMedPubDate></History><ArticleIdList>{ids}</ArticleIdList>{banks}{refs}"
                "</PubmedData></PubmedArticle>")

    def fetch(params):
        asked = params["id"].split(",")
        if params.get("rettype") == "medline":
            body = "".join(
                f"PMID- {p}\r\nOWN - NLM\r\nTI  - {'Étude ñ' if int(p) % 7 == 0 else 'Study'} {p}\r\n"
                f"AB  - Mentions PMID- 999 mid line.\r\n\r\n" for p in asked)
            return ("\r\n" + body).encode("utf-8")
        body = "".join(article(p) for p in asked if H(seed, "gone", p) % 13 != 0)
        return ('<?xml version="1.0" ?>\n<!DOCTYPE PubmedArticleSet PUBLIC "-//NLM//DTD PubMedArticle, '
                '1st January 2024//EN" "https://dtd.nlm.nih.gov/ncbi/pubmed/out/pubmed_240101.dtd">\n'
                f"<PubmedArticleSet>{body}</PubmedArticleSet>").encode("utf-8")

    def transport(endpoint, params):
        if endpoint == "einfo.fcgi":
            return json.dumps({"einforesult": {"dbinfo": [
                {"dbbuild": f"Build-{seed}", "lastupdate": "2026/12/01 06:00"}]}}).encode()
        if endpoint == "esearch.fcgi":
            return mesh_search(params) if params["db"] == "mesh" else search(params)
        if endpoint == "esummary.fcgi":
            return mesh_summary(params)
        return fetch(params)
    return transport


def pmids_for(tag, n=8, universe=60, outside=1):
    chosen = sorted({str(1 + H(tag, i) % universe) for i in range(n)}, key=int)
    return chosen + [str(90000 + H(tag, "o", i) % 1000) for i in range(outside)]


def failing(kind):
    def transport(endpoint, params):
        if kind == "http500":
            raise urllib.error.HTTPError("u", 500, "boom", {}, None)
        if kind == "http429":
            raise urllib.error.HTTPError("u", 429, "slow down", {}, None)
        if kind == "http404":
            raise urllib.error.HTTPError("u", 404, "missing", {}, None)
        if kind == "timeout":
            raise TimeoutError("timed out")
        if kind == "urlerror":
            raise urllib.error.URLError("[Errno 11001] getaddrinfo failed")
        if kind == "html":
            return b"<html>busy</html>"
        if kind == "empty_json":
            return b"{}"
        raise AssertionError(kind)
    return transport


def flaky(inner, failures):
    """Fail the first len(failures) requests (kinds as in failing()), then answer."""
    state = {"n": 0}

    def transport(endpoint, params):
        if state["n"] < len(failures):
            kind = failures[state["n"]]
            state["n"] += 1
            return failing(kind)(endpoint, params)
        return inner(endpoint, params)
    return transport


def after(inner, n, kind):
    """Answer n requests, then fail."""
    state = {"n": 0}

    def transport(endpoint, params):
        state["n"] += 1
        return inner(endpoint, params) if state["n"] <= n else failing(kind)(endpoint, params)
    return transport


def backend_failing(times):
    """Say 'Search Backend failed' inside a normal reply `times` times, then answer."""
    state = {"n": 0}

    def transport(endpoint, params):
        state["n"] += 1
        if state["n"] <= times:
            return b'{"esearchresult": {"ERROR": "Search Backend failed"}}'
        return b'{"esearchresult": {"count": "1", "idlist": ["9"]}}'
    return transport


# ---- the corpus ----------------------------------------------------------------------------
def corpus():
    golden = json.loads(GOLDEN.read_text(encoding="utf-8"))
    dev = [t["query_lines"] for t in json.loads(
        (ROOT / "data" / "benchmark" / "clef2019-intervention-dev.json").read_text(encoding="utf-8"))["topics"]]
    parsed = [s for s in golden["strategies"] if "rows" in s]
    erroring = [s for s in golden["strategies"] if "error" in s]
    multi = [s["lines"] for s in parsed if 2 <= len(s["lines"]) <= 40]
    single = [s["lines"] for s in parsed if len(s["lines"]) == 1]
    return golden, dev, multi, single, erroring


def build_views(golden, dev, multi, single, erroring):
    subset, seen = [], set()

    def add(lines, kind):
        key = json.dumps(lines)
        if key not in seen:
            seen.add(key)
            subset.append((lines, kind))
    for lines in dev:
        add(lines, "dev")
    for lines in multi:
        add(lines, "multi")
    for lines in single[::6]:
        add(lines, "single")
    base = [s[0] for s in single if web.translation(s)[0]["query"]]
    for i in range(0, min(len(base) - 3, 900), 6):  # joined strategies
        a, b, c = base[i], base[i + 1], base[i + 2]
        add([a, b, "1 or 2"], "joined")
        add([a, b, c, "1 and 2", "3 not 4"], "joined")
    for s in erroring[::max(1, len(erroring) // 30)]:
        add(s["lines"], "whole-parse error")
    views = []
    for lines, kind in subset:
        entry = {"kind": kind, "lines": lines}
        entry["translation_view"] = capture(lambda: web.translation_view(lines))
        entry["lint"] = capture(lambda: lint.lint(lines))
        entry["unused"] = capture(lambda: lint.unused(lint.lint(lines)))
        entry["left_out_card"] = capture(lambda: web.left_out_card(web.translation(lines)))
        views.append(entry)
    texts = []
    for t in golden["texts"]:
        texts.append({"text": t["text"],
                      "counts_note": web.counts_note(inputs.counts_removed(t["text"]),
                                                     inputs.notes_removed(t["text"]),
                                                     inputs.headers_removed(t["text"])),
                      "translate": app_translate(t["text"])})
    notes = [{"count": c, "notes": n, "html": web.counts_note(c, n)}
             for c in (0, 1, 2, 7, 120) for n in (0, 1, 3)]
    cards = [{"typed": typed, "records": r, "html": web.download_card(typed, r)}
             for typed in ("1 asthma.ti.", "</textarea><script>x</script> & \"q\" 'a'", "")
             for r in (0, 1, 12, 9999, 10000, 10001, 123456)]
    return {"strategies": views, "texts": texts, "counts_note": notes, "download_card": cards}


def build_stats():
    interval = []
    for total in range(0, 26):
        for found in range(0, total + 1):
            interval.append({"found": found, "total": total, "level": 0.95,
                             "result": capture(lambda: stats.exact_interval(found, total))})
    for found, total, level in [(0, 60, 0.9), (60, 60, 0.9), (30, 60, 0.99), (3, 120, 0.95), (117, 120, 0.8),
                                (1, 7, 0.5), (200, 400, 0.95), (399, 400, 0.99), (5, 1000, 0.95)]:
        interval.append({"found": found, "total": total, "level": level,
                         "result": capture(lambda: stats.exact_interval(found, total, level))})
    for found, total in [(-1, 5), (6, 5), (1, 0)]:
        interval.append({"found": found, "total": total, "level": 0.95,
                         "result": capture(lambda: stats.exact_interval(found, total))})
    needed = [{"recall": r, "level": lv, "result": capture(lambda: stats.needed_without_a_miss(r, lv))}
              for r in (0.5, 0.8, 0.9, 0.95, 0.99, 0.999, 0, 1, 1.5)
              for lv in (0.8, 0.9, 0.95, 0.99)]
    digests = [{"items": items, "digest": stats.digest(items)}
               for items in ([], ["1"], ["2", "1"], ["10", "9", "1"], [1, 2, 3], ["é", "z", "a"], ["b\nc"])]
    pool = [str(n) for n in range(1, 40)]
    spreads = [{"items": pool[:n], "size": k, "result": stats.spread(pool[:n], k)}
               for n, k in ((5, 3), (39, 10), (39, 100), (12, 0))]
    holds = [{"items": pool[:n], "fraction": f, "result": capture(lambda: stats.hold_back(pool[:n], f))}
             for n, f in ((10, 0.3), (39, 0.25), (39, 0.5), (3, 0.1), (20, 0), (20, 1), (7, 0.5))]
    peaks = []
    for i in range(500):
        t = real_dt.datetime(2024, 1, 1, tzinfo=real_dt.timezone.utc) + real_dt.timedelta(
            minutes=H("peak", i) % (4 * 366 * 1440))
        peaks.append({"at": t.isoformat(), "off_peak": eutils.off_peak(t)})
    edges = ["2026-03-08T06:59:59+00:00", "2026-03-08T07:00:00+00:00", "2026-11-01T05:59:59+00:00",
             "2026-11-01T06:00:00+00:00", "2026-12-05T04:59:00+00:00", "2026-12-05T05:00:00+00:00",
             "2026-12-04T20:59:00+00:00", "2026-12-04T21:00:00+00:00", "2026-07-04T01:00:00+00:00"]
    for e in edges:
        peaks.append({"at": e, "off_peak": eutils.off_peak(real_dt.datetime.fromisoformat(e))})
    return {"interval": interval, "needed": needed, "digest": digests, "spread": spreads,
            "hold_back": holds, "off_peak": peaks}


# ---- scenarios -----------------------------------------------------------------------------
def build_scenarios(golden, dev, multi):
    candidates = [lines for lines in multi if 2 <= len(lines) <= 12 and web.translation(lines)[-1]["query"]]
    print(f"{len(candidates)} translatable strategies of 2-12 lines for X-ray scenarios", file=sys.stderr)
    picked = candidates[::max(1, len(candidates) // 36)][:36]
    for i, lines in enumerate(picked):
        seeds = pmids_for(("x", i), n=6 + i % 5, outside=i % 3)
        held = pmids_for(("h", i), n=4, outside=1) if i % 4 == 1 else []
        held = [h for h in held if h not in seeds]
        scenario(f"xray detail synth {i}", "xray",
                 {"lines": lines, "seeds": seeds, "detail": True, "line_counts": i % 2 == 0,
                  "held_out": held, "reveal": i % 8 == 1, "title": f"Strategy {i} <b>&"},
                 synth(f"s{i}"))
        if i % 3 == 0:
            scenario(f"xray plain synth {i}", "xray", {"lines": lines, "seeds": seeds}, synth(f"p{i}", rate=40))
    # development strategies (long): line counts, details, budgets
    for i, lines in enumerate(dev[:8]):
        if not web.translation(lines)[-1]["query"]:
            continue
        seeds = pmids_for(("d", i), n=10, outside=2)
        scenario(f"xray dev {i}", "xray", {"lines": lines, "seeds": seeds, "detail": i % 2 == 0,
                                          "line_counts": True}, synth(f"d{i}"),
                 {"budget": [100, 30, 60, 100][i % 4]})
        scenario(f"run_view dev {i}", "run_view", {"lines": lines, "known": seeds, "line_counts": i % 2 == 1},
                 synth(f"r{i}"))
    # the unit-test fake (a tiny corpus that evaluates real query syntax)
    S, K = test_xray.STRATEGY, test_xray.SEEDS
    for detail in (True, False):
        for counts in (True, False):
            scenario(f"xray test corpus detail={detail} counts={counts}", "xray",
                     {"lines": S, "seeds": K, "detail": detail, "line_counts": counts, "title": "t"},
                     test_xray.fake)
    scenario("xray test corpus held-out", "xray", {"lines": S, "seeds": ["1", "2"], "held_out": ["3", "4", "5"],
                                                   "reveal": False}, test_xray.fake)
    scenario("xray test corpus held-out revealed", "xray", {"lines": S, "seeds": ["1"], "held_out": ["3", "4", "999"],
                                                            "reveal": True, "detail": True}, test_xray.fake)
    scenario("xray no seeds", "xray", {"lines": S, "seeds": []}, test_xray.fake)
    scenario("xray html title", "xray", {"lines": S, "seeds": K, "title": "<img src=x>"}, test_xray.fake)
    scenario("xray non-numeric seed", "xray", {"lines": S, "seeds": ["abc"]}, test_xray.fake)
    scenario("xray seed and held-out overlap", "xray", {"lines": S, "seeds": ["1", " 2 "], "held_out": ["2"]},
             test_xray.fake)
    scenario("xray duplicate and blank seeds", "xray", {"lines": S, "seeds": ["1", "1", "", " ", "2"]}, test_xray.fake)
    scenario("xray untranslatable", "xray", {"lines": ["asthma.ti.", "1 and 7"], "seeds": ["1"]}, test_xray.fake)
    for budget in (0, 1, 2, 4, 5, 7, 9, 12, 20):
        scenario(f"xray budget {budget}", "xray", {"lines": S, "seeds": K, "detail": True, "line_counts": True},
                 test_xray.fake, {"budget": budget})
    scenario("xray line counts keep a spare", "xray", {"lines": S, "seeds": K, "line_counts": True},
             test_xray.fake, {"budget": 17})
    # failing transports
    for kind in ("http500", "http429", "http404", "timeout", "urlerror", "html", "empty_json"):
        scenario(f"xray all requests fail: {kind}", "xray", {"lines": S, "seeds": K}, failing(kind))
        scenario(f"run_view all requests fail: {kind}", "run_view", {"lines": S, "known": K}, failing(kind))
        scenario(f"export all requests fail: {kind}", "export", {"lines": S}, failing(kind))
    scenario("xray info fails once, then recovers", "xray", {"lines": S, "seeds": K},
             flaky(test_xray.fake, ["http500", "timeout"]))
    scenario("xray info fails for good: database note", "xray", {"lines": S, "seeds": K},
             flaky(test_xray.fake, ["http500", "http500", "http500"]))
    scenario("xray fails after the search", "xray", {"lines": S, "seeds": K, "detail": True},
             after(test_xray.fake, 6, "timeout"))
    scenario("run_view fails when listing records", "run_view", {"lines": S, "known": K},
             after(test_xray.fake, 11, "http500"))
    scenario("run_view tiny budget", "run_view", {"lines": S, "known": K}, test_xray.fake, {"budget": 9})
    scenario("run_view no budget", "run_view", {"lines": S, "known": K}, test_xray.fake, {"budget": 0})
    scenario("run_view test corpus counts", "run_view",
             {"lines": S, "known": K, "line_counts": True,
              "typed": "\n".join(f"{n}. {line}" for n, line in enumerate(S, 1))}, test_xray.fake)
    scenario("run_view test corpus no known", "run_view", {"lines": S, "known": []}, test_xray.fake)
    scenario("run_view typed text with metacharacters", "run_view",
             {"lines": ["asthma.ti.", "1 and textarea.ti."], "known": ["1"],
              "typed": "1 asthma.ti.\n2 1 and \"</textarea>\".ti. 'q' \"d\" &"}, synth("meta"))
    scenario("run_view limited by a date", "run_view",
             {"lines": ["asthma.ti.", "limit 1 to yr=2010-2012"], "known": ["1", "2", "3"]}, synth("date"))
    scenario("run_view unrecognised heading repaired", "run_view",
             {"lines": test_headings.STRATEGY, "known": ["1", "2"]}, test_headings.transport())
    scenario("headings repaired", "headings_search", {"lines": test_headings.STRATEGY, "retmax": 20},
             test_headings.transport())
    scenario("xray heading repaired", "xray",
             {"lines": test_headings.STRATEGY, "seeds": ["1", "2", "3"], "detail": True}, test_headings.transport())
    for i, mesh in enumerate([{}, {"1": ("descriptor", ["Something Else"])},
                              {"1": ("supplementary-record", ["X", "Dental cavity liners"])},
                              {"1": ("descriptor", ["A", "Dental Cavity Liners"]),
                               "2": ("descriptor", ["B", "Dental Cavity Liners"])}]):
        scenario(f"headings doubtful match {i}", "headings_search", {"lines": test_headings.STRATEGY},
                 test_headings.transport(mesh))
    scenario("headings narrower drug classes (unit-test tree)", "headings_search",
             {"lines": ["exp Receptor Antagonists/", "asthma.ti.", "1 and 2"], "retmax": 5}, test_headings.tree)
    lists = [["exp Beta Blockers/", "exp Diuretics/", "asthma.ti.", "1 or 2", "3 and 4"],
             ["exp Statins/", "Heart Failure/", "1 and 2"],
             ["exp Heart Failure/", "exp Receptor Antagonists/", "1 or 2"],
             ["exp Aspirin/", "exp Anti-Inflammatory Agents/", "pain.ti,ab.", "(1 or 2) and 3"],
             ["Dental cavity liners/", "exp Asthma/", "1 or 2"],
             ["exp Mouth Neoplasms/", "exp Cardiovascular Agents/", "1 and 2"]]
    for i, names in enumerate(lists):
        for k in range(3):
            scenario(f"headings synth {i}.{k}", "headings_search", {"lines": names, "retmax": 10 + k},
                     synth(f"hd{i}{k}"))
        scenario(f"xray heading synth {i}", "xray", {"lines": names, "seeds": pmids_for(("hx", i)), "detail": True},
                 synth(f"hx{i}"))
    scenario("narrower classes from the unit test", "client",
             {"calls": [["narrower_drug_classes", [["Receptor Antagonists", "Asthma"]]],
                        ["narrower_drug_classes", [[]]], ["mesh_heading", ["receptor antagonists"]]]},
             test_headings.tree)
    # direct client calls
    scenario("client search and warnings", "client", {"calls": [
        ["search", ["asthma", 0]], ["search", ["asthma", 5]], ["search", ["x[mh]", 3]], ["info", []],
        ["matching", [None, []]], ["matching", [None, ["1", "2", "3"]]], ["matching", ["asthma", ["1", "2"], 1]],
        ["describe", [["1", "2", "3", "13"]]], ["describe", [[]]], ["medline", [["1", "2", "3"]]],
        ["medline", [[]]], ["mesh_heading", ["asthma"]], ["mesh_heading", ["Beta Blockers"]],
        ["narrower_drug_classes", [["Beta Blockers", "Diuretics", "Statins", "Aspirin"]]],
        ["narrower_drug_classes", [[]]]]}, synth("c1"))
    scenario("client matching in chunks", "client",
             {"calls": [["matching", [None, [str(n) for n in range(1, 31)], 7]],
                        ["matching", ["q", [str(n) for n in range(1, 31)], 7]]]}, synth("c2"))
    bad_bodies = {
        "not json": b"<html>busy</html>", "empty object": b"{}", "error key": b'{"esearchresult": {"ERROR": "bad"}}',
        "error list": b'{"esearchresult": {"ERROR": ["a", 1, null, true]}}',
        "count x": b'{"esearchresult": {"count": "x", "idlist": []}}',
        "count null": b'{"esearchresult": {"count": null, "idlist": []}}',
        "no idlist": b'{"esearchresult": {"count": "1"}}',
        "count with spaces": b'{"esearchresult": {"count": " 2 ", "idlist": ["1", "2"]}}',
        "count float": b'{"esearchresult": {"count": 2.7, "idlist": ["1", "2"]}}',
        "count underscore": b'{"esearchresult": {"count": "1_0", "idlist": []}}',
        "raw newline in string": b'{"esearchresult": {"count": "1", "idlist": ["1"], "warninglist": {"outputmessages": ["a\nb\tc"]}}}',
        "idlist is a string": b'{"esearchresult": {"count": "2", "idlist": "ab"}}',
        "backend failed": b'{"esearchresult": {"ERROR": "Search Backend failed"}}',
        "warnings not dict": b'{"esearchresult": {"count": "0", "idlist": [], "warninglist": []}}',
        "warnings dict": b'{"esearchresult": {"count": "0", "idlist": [], "errorlist": {"phrasesnotfound": ["a", "a", "b"], "x": ["a"]}, "warninglist": {"phrasesnotfound": ["a"]}}}',
        "array": b"[1, 2]", "string": b'"esearchresult"',
    }
    for name, payload in bad_bodies.items():
        scenario(f"reply: {name}", "client",
                 {"calls": [["search", ["a", 0]], ["matching", [None, ["1", "2"]]], ["info", []],
                            ["mesh_heading", ["x"]], ["narrower_drug_classes", [["x"]]],
                            ["describe", [["1"]]], ["medline", [["1"]]]]},
                 lambda e, p, payload=payload: payload, {"retries": 2})
    scenario("search backend failed then fine", "client", {"calls": [["search", ["a", 0]]]}, backend_failing(1))
    scenario("search backend failed twice then fine", "client", {"calls": [["search", ["a", 0]]]}, backend_failing(2))
    scenario("search backend failed every time", "client", {"calls": [["search", ["a", 0]]]}, backend_failing(99))
    scenario("retries 1 and delay", "client", {"calls": [["search", ["a", 0]], ["search", ["b", 0]]]},
             failing("http500"), {"retries": 1, "delay": 1.5})
    scenario("retries 5", "client", {"calls": [["search", ["a", 0]]]}, failing("timeout"), {"retries": 5, "budget": 4})
    scenario("budget 3 retries 3", "client", {"calls": [["search", ["a", 0]], ["info", []]]}, failing("http500"),
             {"budget": 3})
    scenario("oversize reply", "client", {"calls": [["search", ["a", 0]]]},
             lambda e, p: b"x" * (eutils.MAX_BYTES + 1), {"retries": 1})
    xml_cases = {
        "ok": "<PubmedArticleSet><PubmedArticle><MedlineCitation><PMID>1</PMID></MedlineCitation></PubmedArticle></PubmedArticleSet>",
        "wrong root": "<Other/>", "error element": "<PubmedArticleSet><ERROR>x</ERROR></PubmedArticleSet>",
        "not xml": "{\"a\": 1}", "unclosed": "<PubmedArticleSet><PubmedArticle>", "mismatch": "<a><b></a></b>",
        "entity": "<PubmedArticleSet>&nbsp;</PubmedArticleSet>", "bare ampersand": "<PubmedArticleSet>a & b</PubmedArticleSet>",
        "cdata and comment": "<PubmedArticleSet><!-- c --><PubmedArticle><MedlineCitation><PMID>2</PMID><Article><ArticleTitle><![CDATA[a <b> &]]> c<i>d</i>e</ArticleTitle></Article></MedlineCitation></PubmedArticle></PubmedArticleSet>",
        "numeric refs": "<PubmedArticleSet><PubmedArticle><MedlineCitation><PMID>3</PMID><Article><ArticleTitle>&#233;&#x4e2d;&amp;&lt;</ArticleTitle></Article></MedlineCitation></PubmedArticle></PubmedArticleSet>",
        "no pmid": "<PubmedArticleSet><PubmedArticle><MedlineCitation></MedlineCitation></PubmedArticle></PubmedArticleSet>",
        "empty set": "<PubmedArticleSet/>", "two roots": "<PubmedArticleSet/><PubmedArticleSet/>",
        "junk after": "<PubmedArticleSet/>junk", "empty": "",
        "attributes": "<PubmedArticleSet><PubmedArticle><MedlineCitation><PMID Version=\"1\">4</PMID></MedlineCitation><PubmedData><ArticleIdList><ArticleId IdType=\"doi\"> 10.1/ABC </ArticleId><ArticleId IdType=\"pubmed\">4</ArticleId></ArticleIdList></PubmedData></PubmedArticle></PubmedArticleSet>",
        "bom and crlf": "﻿<PubmedArticleSet>\r\n<PubmedArticle>\r\n<MedlineCitation><PMID>5</PMID><Article><ArticleTitle>a\r\nb</ArticleTitle></Article></MedlineCitation></PubmedArticle></PubmedArticleSet>",
    }
    for name, payload in xml_cases.items():
        scenario(f"describe xml: {name}", "client", {"calls": [["describe", [["1", "2", "3", "4", "5"]]]]},
                 lambda e, p, payload=payload: payload.encode("utf-8"))
    medline_cases = {
        "ok": "\r\nPMID- 1\r\nTI  - a\r\n\r\nPMID- 2\r\nTI  - b\r\n", "missing": "PMID- 1\r\nTI  - a\r\n",
        "extra": "PMID- 1\r\n\r\nPMID- 2\r\n\r\nPMID- 3\r\n", "mid line": "PMID- 1\r\nAB  - PMID- 2 inside\r\n\r\nPMID- 2\r\n",
        "lf only": "PMID- 1\nTI  - a\n\nPMID- 2 \nTI  - b\n", "empty": "",
        "trailing spaces": "PMID- 1   \r\n\r\nPMID- 2\t\r\n", "no final newline": "PMID- 1\r\n\r\nPMID- 2",
    }
    for name, payload in medline_cases.items():
        scenario(f"medline: {name}", "client", {"calls": [["medline", [["1", "2"]]]]},
                 lambda e, p, payload=payload: payload.encode("utf-8"))
    scenario("medline chunks", "client", {"calls": [["medline", [[str(n) for n in range(1, 8)], 3]]]}, synth("ml"))
    for clock, budget, calls, label in [
            (["2026-12-02T15:00:00+00:00"], 150, 1, "polite refused on a weekday"),
            (["2026-12-05T15:00:00+00:00"], 150, 1, "polite allowed on a weekend"),
            (["2026-12-05T15:00:00+00:00", "2026-12-07T15:00:00+00:00"], 105, 105, "polite until off-peak ends"),
            (["2026-12-02T15:00:00+00:00"], 100, 100, "polite within the peak budget")]:
        scenario(f"client {label}", "client", {"calls": [["search", [f"t{n}", 0]] for n in range(calls)]},
                 lambda e, p: b'{"esearchresult": {"count": "0", "idlist": []}}',
                 {"budget": budget, "polite": True, "clock": clock, "delay": 0.0})
    # export
    for i in range(10):
        lines = candidates[(i * 7) % len(candidates)]
        scenario(f"export nbib synth {i}", "export", {"lines": lines, "form": "nbib"}, synth(f"e{i}"))
        scenario(f"export pmids synth {i}", "export", {"lines": lines, "form": "pmids"}, synth(f"f{i}"))
    scenario("export unknown format", "export", {"lines": S, "form": "../x"}, test_xray.fake)
    for label, factory in [("450 records", lambda: test_export.pubmed(450)), ("3 records", lambda: test_export.pubmed()),
                           ("too many", lambda: test_export.pubmed(10_001, sent=3)),
                           ("none", lambda: test_export.pubmed(0)),
                           ("short list", lambda: test_export.pubmed(5, sent=4)),
                           ("dropped record", lambda: test_export.pubmed(3, drop=("2",)))]:
        scenario(f"export unit-test fake: {label}", "export", {"lines": test_export.STRATEGY, "form": "nbib"},
                 factory().transport)
    scenario("export pmids from the 450 fake", "export", {"lines": test_export.STRATEGY, "form": "pmids"},
             test_export.pubmed(450).transport)
    # page-level flows
    typed = "\n".join(f"{n}. {line}" for n, line in enumerate(S, 1))
    scenario("app run typed numbered", "app_run", {"text": typed, "known": "\n".join(K), "counts": False}, test_xray.fake)
    scenario("app run counts", "app_run", {"text": typed, "known": "PMID: 1\n2,\n3;", "counts": True}, test_xray.fake)
    scenario("app run bad pmid", "app_run", {"text": typed, "known": "abc"}, test_xray.fake)
    scenario("app run empty strategy", "app_run", {"text": "  \n", "known": ""}, test_xray.fake)
    scenario("app run bad numbers", "app_run", {"text": "1 asthma.ti.\n3 wheeze.ti.", "known": ""}, test_xray.fake)
    scenario("app run refused strategy", "app_run", {"text": "1 asthma.ti.\n2 1 and 9", "known": "1"}, test_xray.fake)
    scenario("app run too many lines", "app_run", {"text": "\n".join(["asthma.ti."] * 401), "known": ""}, test_xray.fake)
    scenario("app run line too long", "app_run", {"text": "a" * 20001, "known": ""}, test_xray.fake)
    scenario("app run too many pmids", "app_run", {"text": typed, "known": "\n".join(str(n) for n in range(1, 502))},
             test_xray.fake)
    scenario("app run result counts removed", "app_run",
             {"text": "asthma.ti. (12)\nwheeze.ti. (3)\n1 or 2 (15)", "known": "1"}, test_xray.fake)
    scenario("app run notes removed", "app_run",
             {"text": "1 asthma.ti.\n[a note]\n2 wheeze.ti.\n3 1 or 2", "known": "1"}, test_xray.fake)
    scenario("app run unused line and dropped limit", "app_run",
             {"text": "1 asthma.ti.\n2 wheeze.ti.\n3 limit 1 to english language", "known": "1"}, test_xray.fake)
    scenario("app run pubmed down", "app_run", {"text": typed, "known": "1"}, failing("http500"))
    scenario("app run pubmed html", "app_run", {"text": typed, "known": "1"}, failing("html"))
    scenario("app export nbib", "app_export", {"text": typed, "format": "nbib"}, test_export.pubmed(4).transport)
    scenario("app export pmids", "app_export", {"text": typed, "format": "pmids"}, test_export.pubmed(4).transport)
    scenario("app export bad format", "app_export", {"text": typed, "format": "zip"}, test_export.pubmed(4).transport)
    scenario("app export refused", "app_export", {"text": "asthma.ti.\n1 and 5", "format": "nbib"},
             test_export.pubmed(4).transport)
    scenario("app export none", "app_export", {"text": typed, "format": "nbib"}, test_export.pubmed(0).transport)
    scenario("app export empty", "app_export", {"text": "", "format": "nbib"}, test_export.pubmed(0).transport)
    for i, text in enumerate([t["text"] for t in golden["texts"] if "\n" in t["text"]][:25]):
        scenario(f"app run golden text {i}", "app_run", {"text": text, "known": "1\n2"}, synth(f"g{i}"))


def main():
    golden, dev, multi, single, erroring = corpus()
    data = {"clock": {"now": FIXED_NOW.isoformat(), "today": FIXED_TODAY}}
    data["views"] = build_views(golden, dev, multi, single, erroring)
    data["stats"] = build_stats()
    build_scenarios(golden, dev, multi)
    data["scenarios"] = SCENARIOS
    OUT.parent.mkdir(parents=True, exist_ok=True)
    data = {"_note": NOTE, **data}
    OUT.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    ok = sum("ok" in s["outcome"] for s in SCENARIOS)
    requests = sum(len(s["requests"]) for s in SCENARIOS)
    print(f"{len(data['views']['strategies'])} strategies in the views oracle, {len(data['views']['texts'])} texts, "
          f"{len(SCENARIOS)} scenarios ({ok} ok, {len(SCENARIOS) - ok} errors), {requests} recorded requests, "
          f"{OUT.stat().st_size / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
