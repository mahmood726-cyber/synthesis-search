"""Count what OpenAlex's own translations retrieve, through its documented API.

The by-hand half is scripts/openalex_form.py; the rules are docs/openalex-protocol.md.
No account or key is used: OpenAlex allows US$0.10 a day without one. Replies are
cached, so a stopped run carries on.

    python scripts/openalex_run.py path/to/openalex-pasted.json
"""
import datetime as dt
import json
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]

import benchmark  # noqa: E402
import heldout_dta  # noqa: E402
import openalex_sample  # noqa: E402
from allsearch import eutils, fidelity, stats  # noqa: E402

API = "https://api.openalex.org"
CACHE = ROOT / "data" / "raw" / "openalex" / "cache.json"
OURS = ROOT / "reports" / "openalex-allsearch.json"
OUT = ROOT / "reports" / "openalex-api.json"
MOST_CALLS = 200
CHUNK = 100  # OpenAlex's limit of values in one condition
TRIES = 3  # of one request that OpenAlex marks as timed out
PMID_URL = "https://pubmed.ncbi.nlm.nih.gov/"


OQL_WORDS = {"works", "where", "title", "abstract", "keywords", "about", "within", "words",
             "each", "other", "year", "with", "that", "have", "from", "through", "since"}
LOOKS_LIKE = 0.8  # share of the pasted query's words that the strategy must contain


def plausible(lines, oql):
    """Does a pasted query resemble the strategy it was pasted for?

    Catches a query copied under the wrong card. The words of the query (leaving out the
    query language's own) must mostly occur in the strategy's text. This is a check for a
    slip, not for a correct translation.
    """
    known = set(re.findall(r"[a-z]{4,}", " ".join(lines).lower()))
    words = [w for w in re.findall(r"[a-z]{4,}", oql.lower()) if w not in OQL_WORDS]
    return not words or sum(w in known for w in words) / len(words) >= LOOKS_LIKE


class Stop(RuntimeError):
    """The service refused, or sent something that cannot be trusted."""


def _post(url, payload):
    request = urllib.request.Request(
        url, data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json", "User-Agent": "allsearch-dev"})
    try:
        with urllib.request.urlopen(request, timeout=90) as reply:
            return reply.status, reply.read()
    except urllib.error.HTTPError as error:
        return error.code, error.read()
    except OSError as error:
        raise Stop(f"OpenAlex could not be reached: {error}") from error


class Client:
    def __init__(self, transport=_post, cache=None, save=lambda c: None):
        self.transport, self.save = transport, save
        self.cache = {} if cache is None else cache
        self.used = 0
        self.touched = set()  # the days of the replies a measurement used

    def _call(self, path, payload):
        key = stats.digest([path, json.dumps(payload, sort_keys=True)])
        if key in self.cache:
            self.touched.add(self.cache[key].get("on", "2026-12-01 (not recorded)"))
            return self.cache[key]
        for _ in range(TRIES):
            if self.used >= MOST_CALLS:
                raise Stop(f"{MOST_CALLS} requests made; run again to continue")
            self.used += 1
            status, body = self.transport(API + path, payload)
            try:
                data = json.loads(body.decode("utf-8"))
            except ValueError as error:
                raise Stop(f"OpenAlex sent an unreadable reply (status {status})") from error
            if status != 200:
                raise Stop(f"OpenAlex status {status}: {str(data)[:300]}")
            # A long search can overrun OpenAlex's time limit once and finish when asked
            # again.
            if not (data.get("meta") or {}).get("timed_out"):
                break
        if "validation" in data:  # the free query check
            kept = {"validation": data["validation"], "oqo": data.get("oqo"),
                    "oql": data.get("oql")}
        else:
            meta = data.get("meta") or {}
            if not isinstance(meta.get("count"), int) or meta.get("timed_out"):
                raise Stop("OpenAlex sent no complete count")
            kept = {"count": meta["count"],
                    "pmids": [(w.get("ids") or {}).get("pmid") for w in data.get("results", [])]}
        kept["on"] = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d")
        self.touched.add(kept["on"])
        self.cache[key] = kept
        self.save(self.cache)
        return kept

    def check(self, oql):
        """The pasted query in OpenAlex's structured form, or None if it is not accepted."""
        reply = self._call("/query", {"oql": oql})
        oqo = reply["oqo"]
        if reply["validation"].get("valid") is not True or not oqo \
                or oqo.get("get_rows") != "works":
            return None
        return oqo

    def count(self, oqo):
        return self._call("/?per_page=1", {"oqo": oqo})["count"]

    def which(self, oqo, pmids):
        """Those of these PubMed IDs that the query returns."""
        pmids, found = sorted(set(map(str, pmids)), key=int), set()
        for start in range(0, len(pmids), CHUNK):
            chunk = pmids[start:start + CHUNK]
            asked = narrowed(oqo, {"join": "or", "filters": [
                {"column_id": "ids.pmid", "value": p} for p in chunk]})
            page, read, total = 1, 0, 1
            while read < total:
                if page > 5:
                    raise Stop("far more works than identifiers asked for")
                reply = self._call(f"/?per_page={CHUNK}&page={page}", {"oqo": asked})
                total, read, page = reply["count"], read + len(reply["pmids"]), page + 1
                got = {p.rstrip("/").removeprefix(PMID_URL) for p in reply["pmids"] if p}
                if not got <= set(chunk):
                    raise Stop("OpenAlex returned a record that was not asked for")
                found |= got
                if read < total and not reply["pmids"]:
                    raise Stop("OpenAlex stopped listing before its own count")
        return found


def narrowed(oqo, condition):
    """The query with one more condition that must also hold."""
    return dict(oqo, filter_rows=list(oqo.get("filter_rows") or []) + [condition])


def share_passes(retrieved, sampled, original):
    """(passes, undecided), as the protocol says."""
    if sampled >= original:  # every record sampled: the share is exact
        return retrieved / sampled >= 0.99, False
    if retrieved <= 95 * sampled / 100:
        return False, False
    return True, retrieved < sampled


def measure(row, pasted, client, available, cutoff):
    """One strategy. available: original records still in PubMed."""
    if pasted["status"] == "error":
        return {"id": row["id"], "translated": False, "message": pasted.get("message", ""),
                "passes": False}
    if not plausible(row["lines"], pasted["oql"]):
        return {"id": row["id"], "unmeasured": "the pasted query does not resemble this strategy"}
    if pasted.get("strategy_sha256") not in (None, stats.digest(row["lines"])):
        return {"id": row["id"], "unmeasured": "the pasted query was made for another text"}
    client.touched = set()
    oqo = client.check(pasted["oql"])
    if oqo is None:  # most likely a copying slip, so not counted against OpenAlex
        return {"id": row["id"], "unmeasured": "OpenAlex does not accept the pasted query"}
    everything = {"get_rows": "works", "filter_rows": []}
    held = client.which(everything, row["sample"])
    got = client.which(oqo, row["sample"])
    included = client.which(oqo, row["included"]) if row["included"] else set()
    year = int(cutoff[:4]) - 1
    records = client.count(narrowed(
        oqo, {"column_id": "publication_year", "value": year, "operator": "<="}))
    ok, undecided = share_passes(len(got), len(row["sample"]), row["original"])
    widening = records / available
    return {"id": row["id"], "translated": True, "query": pasted["oql"],
            "differences": pasted.get("message", ""), "sampled": len(row["sample"]),
            "held": len(held), "retrieved": len(got), "included": len(row["included"]),
            "included_found": len(included), "records": records, "year_to": year,
            "available": available, "widening": widening, "undecided": ok and undecided,
            "share_ok": ok, "counted_on": sorted(client.touched), "passes": ok and widening <= 2}


def decision(results, ours_passed, strategies=openalex_sample.STRATEGIES):
    measured = [r for r in results if "passes" in r]
    if len(measured) < strategies:
        return f"none: {len(measured)} of {strategies} measured"
    theirs = sum(r["passes"] for r in measured)
    return ("AllSearch stops competing on translation" if theirs >= ours_passed
            else "the plan continues unchanged")


def dates(rows, ours, cache, save):
    """{topic: (original records still in PubMed, estimated search date)}."""
    saved = {r["id"]: r for r in ours["strategies"]}
    splits = {name: bench for name, bench, _ in openalex_sample.SETS}
    repo = ROOT / "data" / "external" / "clef-tar"
    out, client = {}, None
    for row in rows:
        known = saved.get(row["id"]) or {}
        if known.get("cutoff"):
            out[row["id"]] = (row["original"] - known["no_longer_in_pubmed"], known["cutoff"])
            continue
        if f"date {row['id']}" in cache:
            out[row["id"]] = tuple(cache[f"date {row['id']}"])
            continue
        # Refused by AllSearch, so never dated: ask PubMed, as a small daytime job.
        client = client or eutils.PubMed()
        data = json.loads((ROOT / "data" / "benchmark" /
                           f"{splits[row['set']]}.json").read_text("utf-8"))
        originals = (heldout_dta.originals(repo, data) if row["set"] == "dta" else
                     benchmark.original_results(repo, data["commit"], data["split"]))
        available = client.matching(None, sorted(set(originals[row["id"]]), key=int),
                                    size=fidelity.CHUNK)
        cutoff = fidelity._cutoff(client, available) if available else None
        if not cutoff:
            raise Stop(f"{row['id']}: no search date could be estimated")
        out[row["id"]] = cache[f"date {row['id']}"] = (len(available), cutoff)
        save(cache)
    return out


def main(argv=None):
    args = sys.argv[1:] if argv is None else argv
    if len(args) != 1:
        print(__doc__, file=sys.stderr)
        return 2
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    try:
        pasted = json.loads(Path(args[0]).read_text("utf-8-sig"))
        rows = json.loads(openalex_sample.OUT.read_text("utf-8"))
        ours = json.loads(OURS.read_text("utf-8"))
        ready = [r for r in rows if pasted.get(r["id"], {}).get("status")]
        CACHE.parent.mkdir(parents=True, exist_ok=True)
        cache = json.loads(CACHE.read_text("utf-8")) if CACHE.exists() else {}

        def save(c):
            CACHE.write_text(json.dumps(c), encoding="utf-8")

        known = dates(ready, ours, cache, save)
        client = Client(cache=cache, save=save)
        results = []
        for row in ready:
            results.append(measure(row, pasted[row["id"]], client, *known[row["id"]]))
            r = results[-1]
            print(r["id"], r.get("unmeasured") or (
                "not translated" if not r["translated"] else
                f"retrieved {r['retrieved']}/{r['sampled']} | times {r['widening']:.2f}"),
                  "" if "passes" not in r else ("pass" if r["passes"] else "FAIL"), flush=True)
            report = {"status": "development", "requests_this_run": client.used,
                      "openalex_passed": sum(r.get("passes", False) for r in results),
                      "allsearch_passed": ours["passed"],
                      "decision": decision(results, ours["passed"]), "strategies": results}
            OUT.write_text(json.dumps(report, indent=1) + "\n", encoding="utf-8", newline="\n")
    except (Stop, eutils.PubMedError, ValueError, KeyError, OSError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    print("decision:", decision(results, ours["passed"]), "| OpenAlex requests", client.used)
    return 0


if __name__ == "__main__":
    sys.exit(main())
