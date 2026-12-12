"""Resolve each reference DOI against Crossref (or DataCite) and each PMID against PubMed; print title, first
author, year, journal and whether the PMID's DOI equals the cited DOI.   python verify_references.py > ../reference_check.txt"""
import io
import json
import sys
import time
import urllib.parse
import urllib.request

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
# Reference 12 (CEUR-WS vol 2380, paper 250) has no DOI and is checked by hand on the volume page.
REFS = {
    1: ("10.1002/9781119536604.ch4", None, "Lefebvre", 2019, "searching for and selecting studies"),
    2: ("10.1186/s13643-017-0644-y", "29208034", "Bramer", 2017, "database combinations"),
    3: ("10.1002/jrsm.1378", "31614060", "Gusenbauer", 2020, "academic search systems"),
    4: ("10.1016/j.jclinepi.2006.01.007", "16980145", "Sampson", 2006, "errors in search strategies"),
    5: ("10.5195/jmla.2019.567", "31019390", "Salvador", 2019, "errors in search strategies"),
    6: ("10.1016/j.jclinepi.2016.01.021", "27005575", "McGowan", 2016, "press peer review"),
    7: ("10.1186/s13643-020-01542-z", "33499930", "Rethlefsen", 2021, "prisma-s"),
    8: ("10.1002/jrsm.1314", "30067314", "Wanner", 2019, "conversion of search strategies"),
    9: ("10.5195/jmla.2020.834", "32256231", "Clark", 2020, "polyglot"),
    10: ("10.1145/3269206.3269215", None, "Scells", 2018, "searchrefiner"),
    11: ("10.1186/1471-2288-6-33", "16848895", "Sampson", 2006, "relative recall"),
    13: ("10.5281/zenodo.23687208", None, "van der Kuil", 2026, "synergy+"),
    14: ("10.1093/nar/gkaa994", "33180112", "Ferguson", 2021, "europe pmc"),
}
UA = {"User-Agent": "reference-check/1.0 (mailto:none@example.invalid)"}


def get(url):
    for attempt in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
                return json.loads(r.read().decode("utf-8"))
        except Exception as e:  # bounded retry
            last = e
            time.sleep(2)
    return {"_error": str(last)}


for n, (doi, pmid, author, year, words) in REFS.items():
    print(f"[{n}] DOI {doi}")
    c = get("https://api.crossref.org/works/" + urllib.parse.quote(doi))
    if "message" in c:
        m = c["message"]
        title = (m.get("title") or [""])[0]
        fam = (m.get("author") or [{}])[0].get("family", "")
        yr = ((m.get("issued") or {}).get("date-parts") or [[None]])[0][0]
        print(f"    Crossref: {title[:100]} | {fam} | {yr} | {(m.get('container-title') or [''])[0][:50]}")
        print(f"    title ok: {words.lower() in title.lower()}; author ok: {author.lower() in fam.lower()}; year ok: {yr == year}")
    else:
        d = get("https://api.datacite.org/dois/" + urllib.parse.quote(doi))
        a = d.get("data", {}).get("attributes")
        if a:
            title = a["titles"][0]["title"]
            fam = (a.get("creators") or [{}])[0].get("name", "")
            print(f"    DataCite: {title[:100]} | {fam} | {a.get('publicationYear')}")
            print(f"    title ok: {words.lower() in title.lower()}; author ok: {author.lower() in fam.lower()}; year ok: {a.get('publicationYear') == year}")
        else:
            print("    NOT RESOLVED:", c.get("_error"), d.get("_error"))
    if pmid:
        e = get(f"https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esummary.fcgi?db=pubmed&id={pmid}&retmode=json")
        r = e.get("result", {}).get(pmid)
        if r:
            ids = {i["idtype"]: i["value"] for i in r.get("articleids", [])}
            print(f"    PubMed: {r['title'][:90]} | {r['authors'][0]['name'] if r.get('authors') else ''} | {r['pubdate']} | {r['source']}")
            print(f"    PubMed DOI = cited DOI: {ids.get('doi', '').lower() == doi.lower()} ({ids.get('doi')})")
        else:
            print("    PMID NOT RESOLVED:", e.get("_error"))
    time.sleep(0.5)
