"""Fetch the open-access reviews of docs/published-protocol.md from PubMed Central.

    python -I scripts/published_fetch.py <data folder outside the repository> [heart|narrow]
"""
import json
import re
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from allsearch import eutils  # noqa: E402

QUERY = ('"Cochrane Database Syst Rev"[journal] AND "open access"[filter] AND (heart[title] OR cardiac[title] OR '
         'coronary[title] OR hypertension[title] OR stroke[title] OR "atrial fibrillation"[title]) AND 2021:2026[pdat]')


NARROW = ('"Cochrane Database Syst Rev"[journal] AND "open access"[filter] AND (diabetes[title] OR asthma[title] OR '
          'cancer[title] OR pain[title] OR depression[title] OR pregnancy[title] OR infection[title]) '
          'AND 2021:2026[pdat]')
SETS = {"heart": (QUERY, 100), "narrow": (NARROW, 100)}  # docs/published-protocol.md, narrow-words-protocol.md


def fetch(number):
    for attempt in range(4):
        time.sleep(1 + 5 * attempt)
        try:
            return eutils._http("efetch.fcgi", {"db": "pmc", "id": number, "tool": eutils.TOOL}, timeout=180)
        except OSError as error:  # HTTPError is one
            problem = error
    print(f"PMC{number}: not fetched: {problem}")
    return None


def main(folder, name="heart"):
    folder = Path(folder)
    query, retmax = SETS[name]
    listing = folder / "ids.json"
    if not listing.exists():
        body = eutils._http("esearch.fcgi", {"db": "pmc", "term": query, "retmode": "json",
                                             "retmax": retmax, "sort": "pub_date",
                                             "tool": eutils.TOOL})
        listing.write_text(json.dumps(json.loads(body)["esearchresult"]["idlist"]), encoding="utf-8")
    for number in json.loads(listing.read_text(encoding="utf-8")):
        out = folder / f"PMC{number}.xml"
        if out.exists():
            continue
        body = fetch(number)
        if body is None:
            continue
        if len(body) > eutils.MAX_BYTES:
            print(f"PMC{number}: larger than the size limit, not kept")
            continue
        out.write_bytes(body)
        print(f"PMC{number}: {len(body):,} bytes")


BUCKET = "https://pmc-oa-opendata.s3.amazonaws.com/"
WANTED = ("searchStrategy", "characteristicsOfIncludedStudies")


def get(url):
    for attempt in range(4):
        time.sleep(0.5 + 5 * attempt)
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "allsearch/0.1"}),
                                        timeout=180) as response:
                return response.read(eutils.MAX_BYTES + 1)
        except OSError as error:
            problem = error
    print(f"{url}: not fetched: {problem}")
    return None


def supplements(folder):
    """The strategy and included-study supplement files of each fetched review."""
    folder = Path(folder)
    for number in json.loads((folder / "ids.json").read_text(encoding="utf-8")):
        listing = get(f"{BUCKET}?list-type=2&prefix=PMC{number}.")
        keys = re.findall(r"<Key>([^<]+)</Key>", (listing or b"").decode("utf-8"))
        for key in keys:
            name = key.rsplit("/", 1)[-1]
            out = folder / f"PMC{number}-{name.split('-', 1)[-1]}"
            if not any(w in name for w in WANTED) or out.exists():
                continue
            body = get(BUCKET + urllib.parse.quote(key))
            if body and len(body) <= eutils.MAX_BYTES:
                out.write_bytes(body)
                print(f"{out.name}: {len(body):,} bytes")


if __name__ == "__main__":
    main(*sys.argv[1:3])
    supplements(sys.argv[1])
