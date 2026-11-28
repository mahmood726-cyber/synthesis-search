"""What are the health-review studies that neither PubMed nor Europe PMC returned?

Rules: docs/coverage-protocol.md, departure 2, written before these studies were
looked at. Each is described from Crossref, then searched by title in both sources.
"""
import argparse
import collections
import datetime as dt
import html
import json
import re
import sys
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import coverage  # noqa: E402
from allsearch import eutils, europepmc  # noqa: E402

CROSSREF = "https://api.crossref.org/works/"
OUT = ROOT / "reports" / "coverage-gaps.json"
PAGE = ROOT / "docs" / "coverage-gaps.md"
MINIMUM = 25  # characters a normalised title needs before it can match
MAX_BYTES = 5_000_000


class CrossrefError(RuntimeError):
    pass


def normalise(title):
    """Letters and digits only, lower case, without accents or markup."""
    text = html.unescape(re.sub(r"<[^>]+>", "", html.unescape(title)))
    return "".join(c for c in unicodedata.normalize("NFKD", text).casefold() if c.isalnum())


def same_study(title, year, other_title, other_year):
    wanted = normalise(title)
    if len(wanted) < MINIMUM or normalise(other_title) != wanted:
        return False
    if year and str(other_year).isdecimal():
        return abs(int(year) - int(other_year)) <= 1
    return True


def words(title):
    plain = html.unescape(re.sub(r"<[^>]+>", " ", html.unescape(title)))
    return re.findall(r"[^\W_]+", plain)


def _http(url, timeout=60):
    request = urllib.request.Request(
        url, headers={"User-Agent": "allsearch/0.1", "Accept": "application/json"})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return response.read(MAX_BYTES + 1)


def crossref(doi, transport=_http, sleep=time.sleep, retries=3):
    """The Crossref description of a DOI, or None when Crossref does not know it."""
    for attempt in range(retries):
        sleep(1.1)  # public limit: about one request a second
        try:
            body = transport(CROSSREF + urllib.parse.quote(doi, safe=""))
        except urllib.error.HTTPError as error:
            if error.code == 404:
                return None
            if error.code != 429 and error.code < 500:
                raise CrossrefError(f"Crossref returned HTTP {error.code}") from error
            problem = f"HTTP {error.code}"
        except (OSError, TimeoutError) as error:
            problem = f"{type(error).__name__}: {error}"
        else:
            try:
                work = json.loads(body.decode("utf-8"))["message"]
                year = (work.get("issued", {}).get("date-parts") or [[None]])[0][0]
                return {"title": " ".join((work.get("title") or [""])[0].split()),
                        "type": str(work.get("type", "")),
                        "journal": (work.get("container-title") or [""])[0],
                        "language": str(work.get("language", "")), "year": year}
            except (ValueError, KeyError, TypeError, IndexError, AttributeError) as error:
                raise CrossrefError("Crossref reply did not have the expected fields") from error
        sleep(2 ** attempt)
    raise CrossrefError(f"Crossref unavailable after {retries} attempts: {problem}")


def in_pubmed(client, title, year):
    """PMIDs whose title is the same study. Long titles are searched word by word."""
    terms = [w for w in words(title) if len(w) > 2 and w.lower() not in
             ("and", "or", "not", "the", "for", "with")]
    if not terms:
        return []
    _, ids = client.search(" AND ".join(f"{w}[ti]" for w in dict.fromkeys(terms)), retmax=20)
    return [p for p, r in client.describe(ids).items()
            if same_study(title, year, r["title"], r["year"])]


def in_europepmc(other, title, year):
    query = 'TITLE:"%s"' % " ".join(words(title))
    return [r["source"] + ":" + r["id"] for r in other.search(query, size=25)["results"]
            if same_study(title, year, r["title"], r["year"])]


def unheld(name, client, other):
    """The identified studies of one review that neither source returns."""
    studies = coverage.read_review(coverage.DATA / "datasets" / name / f"{name}_ids.csv")[0]
    pmids = sorted({p for p, _ in studies if p}, key=int)
    dois = sorted({d for _, d in studies if d})
    held_ids = client.matching(None, pmids) | other.matching(None, pmids)
    held_dois = coverage.pubmed_dois(client, dois) | other.dois(dois)
    return [(p, d) for p, d in studies if p not in held_ids and d not in held_dois]


def describe_one(pmid, doi, client, other, lookup):
    row = {"pmid": pmid, "doi": doi, "crossref": lookup(doi) if doi else None,
           "pubmed_by_title": [], "europepmc_by_title": []}
    work = row["crossref"]
    if work and len(normalise(work["title"])) >= MINIMUM:
        row["pubmed_by_title"] = in_pubmed(client, work["title"], work["year"])
        row["europepmc_by_title"] = in_europepmc(other, work["title"], work["year"])
    return row


def summarise(rows):
    unique = list({(r["pmid"], r["doi"]): r for r in rows}.values())
    present = [r for r in unique if r["pubmed_by_title"] or r["europepmc_by_title"]]
    absent = [r for r in unique if r not in present]
    known = [r["crossref"] for r in absent if r["crossref"]]

    def count(values):
        return collections.Counter(v or "not stated" for v in values).most_common()

    return {
        "instances": len(rows), "studies": len(unique),
        "present_after_all": len(present),
        "in_pubmed_by_title": sum(bool(r["pubmed_by_title"]) for r in unique),
        "only_europepmc_by_title": sum(
            bool(r["europepmc_by_title"]) and not r["pubmed_by_title"] for r in unique),
        "still_not_found": len(absent),
        "no_crossref_record": sum(r["crossref"] is None for r in absent),
        "title_too_short_to_search": sum(len(normalise(w["title"])) < MINIMUM for w in known),
        "types": count(w["type"] for w in known),
        "languages": count(w["language"] for w in known),
        "decades": sorted(count(f"{w['year'] // 10 * 10}s" if w["year"] else "" for w in known)),
        "journals": count(w["journal"] for w in known)[:15],
    }


def markdown(result):
    s = result["summary"]

    def table(title, pairs):
        return ["", f"## {title}", "", f"| {title} | Studies |", "|---|---|"] + [
            f"| {str(name).replace('|', '/')} | {n} |" for name, n in pairs]

    lines = ["# The studies in neither source (health reviews)", "",
             f"Run {result['run_at']}. Rules: [coverage-protocol.md](coverage-protocol.md), "
             "departure 2. Numbers: `reports/coverage-gaps.json`.", "",
             f"{s['instances']} review inclusions, {s['studies']} different studies.", "",
             "| Outcome | Studies |", "|---|---|",
             f"| Present after all (same title and year) | {s['present_after_all']} |",
             f"| of these, in PubMed | {s['in_pubmed_by_title']} |",
             f"| of these, found only through Europe PMC | {s['only_europepmc_by_title']} |",
             f"| Still not found | {s['still_not_found']} |",
             f"| of these, unknown to Crossref | {s['no_crossref_record']} |",
             f"| of these, title too short to search | {s['title_too_short_to_search']} |", "",
             "The tables below describe the studies still not found, as Crossref records them. "
             "A different or translated title would hide a study that a source does hold."]
    for key, title in (("types", "Type"), ("languages", "Language"), ("decades", "Decade"),
                       ("journals", "Journal or book (top 15)")):
        lines += table(title, s[key])
    return "\n".join(lines) + "\n"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--budget", type=int, default=700,
                        help="PubMed requests; over 100 only runs off-peak (NCBI policy)")
    args = parser.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    try:
        saved = json.loads(coverage.OUT.read_text(encoding="utf-8"))
        classes = coverage.load_classes(coverage.CLASSES)
        wanted = [r for r in saved["reviews"] if r["status"] == "run"
                  and classes.get(r["id"]) == "health" and r["cells"]["neither"]]
        client, other = eutils.PubMed(budget=args.budget), europepmc.EuropePMC()
        cache, rows, changed = {}, [], []
        for review in wanted:
            missing = unheld(review["id"], client, other)
            if len(missing) != review["cells"]["neither"]:
                changed.append((review["id"], review["cells"]["neither"], len(missing)))
            for pmid, doi in missing:
                if (pmid, doi) not in cache:
                    cache[pmid, doi] = describe_one(pmid, doi, client, other, crossref)
                rows.append(dict(cache[pmid, doi], review=review["id"]))
            print(review["id"], len(missing), flush=True)
        result = {"run_at": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
                  "changed_since_coverage_run": changed, "summary": summarise(rows),
                  "studies": rows}
    except (ValueError, RuntimeError, OSError, KeyError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    OUT.write_text(json.dumps(result, indent=1, ensure_ascii=False) + "\n",
                   encoding="utf-8", newline="\n")
    PAGE.write_text(markdown(result), encoding="utf-8", newline="\n")
    print(json.dumps(result["summary"], ensure_ascii=False))
    print("changed", changed, "requests", client.used, other.used)
    return 0


if __name__ == "__main__":
    sys.exit(main())
