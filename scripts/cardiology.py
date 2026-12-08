"""A first look at searches printed in open-access cardiology reviews.

Rules: docs/cardiology-protocol.md. Article text is held in memory only; extracted lines
and PubMed IDs go to data/raw/ (ignored by git); the saved report holds identifiers,
outcomes and counts.
"""
import argparse
import collections
import datetime as dt
import hashlib
import json
import re
import sys
import time
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]

import fidelity  # noqa: E402  (scripts/fidelity.py)
import heldout_dta  # noqa: E402  (the Ovid and PubMed-syntax marks)
from allsearch import eutils, europepmc, headings, inputs, ovid, pubmed  # noqa: E402

FULL_TEXT = "https://www.ebi.ac.uk/europepmc/webservices/rest/{}/fullTextXML"
HEART = ('(TITLE:"heart failure" OR TITLE:"coronary" OR TITLE:"atrial fibrillation" OR '
         'TITLE:"myocardial infarction" OR TITLE:"hypertension" OR TITLE:"cardiovascular" OR '
         'TITLE:"cardiac")')
DATES = "FIRST_PDATE:[2022-01-01 TO 2026-11-29]"
SETS = {
    "cochrane": f'JOURNAL:"Cochrane Database Syst Rev" AND {HEART} AND OPEN_ACCESS:y AND {DATES}',
    "other": (f'TITLE:"meta-analysis" AND {HEART} AND "Ovid" AND "search strategy" AND '
              f'OPEN_ACCESS:y AND {DATES} AND NOT JOURNAL:"Cochrane Database Syst Rev"'),
}
SAMPLE = {"cochrane": None, "other": 40}
PILOT = "PMC11285297"
SALT = "allsearch-cardio-2026-11-29"
RAW = ROOT / "data" / "raw" / "cardio"
OUT = ROOT / "reports" / "cardiology.json"
MAX_BYTES = 30_000_000
OTHER_DATABASES = re.compile(r"embase|central|cochrane library|cinahl|psyc|web of science|"
                             r"scopus|lilacs|cnki", re.I)
SUPPLEMENT = re.compile(
    r"(?:supplement\w*|appendi\w+|additional file)[^.]{0,150}search\s+(?:strateg|term)|"
    r"(?:strateg\w+|search\s+terms)[^.]{0,200}(?:supplement|appendi|additional file)", re.I)
NUMBERED = re.compile(r"^\s*#?(\d{1,3})(?:[.):]\s*|\s+)(?=\S)")
JOIN = re.compile(r"^(?:#?\d+\s+(?:and|or|not)\s|(?:or|and)\s*/\s*\d|limit\s+\d)", re.I)


def words(element):
    return "" if element is None else " ".join("".join(element.itertext()).split())


def split_lines(element):
    """The text of a paragraph or cell as the lines it was typed on."""
    pieces = [element.text or ""]
    for child in element:
        if child.tag == "break":
            pieces.append("\n")
        else:
            pieces.append("\n".join(split_lines(child)) if child.tag in ("p", "preformat")
                          else "".join(child.itertext()))
        pieces.append(child.tail or "")
    return [line.strip() for line in re.split(r"[\n  ]+", "".join(pieces))
            if line.strip()]


def table_lines(table):
    """One line per row: the strategy cell, with its number if the first cell holds one."""
    out = []
    for row in table.iter("tr"):
        cells = [" ".join(split_lines(c)) for c in row if c.tag in ("td", "th")]
        cells = [c for c in cells if c]
        if not cells:
            continue
        if len(cells) > 1 and re.fullmatch(r"#?\d{1,3}\.?", cells[0]):
            out.append(f"{cells[0]} {cells[1]}")
        else:
            out += [line for c in row for line in split_lines(c)] if len(cells) == 1 \
                else [cells[0]]
    return out


def blocks(root):
    """(label, lines) for every section, list and table that might hold a strategy."""
    parents = {child: parent for parent in root.iter() for child in parent}

    def label(element):
        titles = []
        while element is not None:
            for tag in ("title", "caption", "label"):
                found = element.find(tag)
                if found is not None:
                    titles.append(words(found))
            element = parents.get(element)
        return titles  # nearest first

    for element in root.iter():
        if element.tag in ("sec", "app", "boxed-text", "supplementary-material"):
            lines = []
            for child in element:
                if child.tag in ("p", "preformat"):
                    lines += split_lines(child)
                    for item in child.iter("list-item"):
                        lines += split_lines(item)
                elif child.tag == "list":
                    for item in child.iter("list-item"):
                        lines.append(" ".join(split_lines(item)))
            if lines:
                yield label(element), lines
        elif element.tag == "table-wrap":
            lines = [line for table in element.iter("table") for line in table_lines(table)]
            if lines:
                yield label(element), lines


def strategy_parts(lines):
    """[(lines before it, strategy)]: every run numbered 1, 2, 3; else first to last mark.

    A single block can hold one database's strategy after another, each under a typed
    heading, so each run keeps the unnumbered lines that came before it.
    """
    runs, run, start = [], [], 0
    for position, line in enumerate(lines):
        found = NUMBERED.match(line)
        number = int(found.group(1)) if found else None
        if run and number is None and line.startswith("[") and line.endswith("]"):
            continue  # an author's note between two numbered lines
        if number == len(run) + 1:
            start = position if not run else start
            run.append(line)
            continue
        if run:
            runs.append((start, run))
        run, start = ([line], position) if number == 1 else ([], 0)
    if run:
        runs.append((start, run))
    parts, end = [], 0
    for start, run in runs:
        if len(run) >= 4:
            parts.append((lines[end:start], run))
        end = start + len(run)
    if parts:
        return parts
    marked = [i for i, line in enumerate(lines)
              if heldout_dta.OVID_MARK.search(line) or JOIN.match(line)]
    return [(lines[:marked[0]], lines[marked[0]:marked[-1] + 1])] if marked else []


def looks_ovid(lines):
    if len(lines) < 4:
        return False
    marked = sum(bool(heldout_dta.OVID_MARK.search(line) or JOIN.match(
        NUMBERED.sub("", line))) for line in lines)
    tagged = sum(bool(heldout_dta.PUBMED_TAG.search(line)) for line in lines)
    return marked * 2 >= len(lines) and tagged * 4 < len(lines)


def database(labels):
    """'medline', 'other' or '' from the nearest heading that names a database."""
    for title in labels:
        if re.search(r"medline", title, re.I):
            return "medline"
        if OTHER_DATABASES.search(title):
            return "other"
    return ""


def read_article(raw):
    """What the article's main text prints about its search."""
    root = ET.fromstring(raw)
    medline, unlabelled = [], 0
    for labels, lines in blocks(root):
        for before, part in strategy_parts(lines):
            if not looks_ovid(part):
                continue
            # The nearest typed heading in the block, then the article's own headings.
            name = database(list(reversed(before)) + labels)
            if name == "medline":
                medline.append({"labels": before[-2:] + labels[:3], "lines": part})
            elif not name:
                unlabelled += 1
    text = words(root)
    included = set()
    for refs in root.iter("ref-list"):
        title = words(refs.find("title")).lower()
        if "included in this review" in title or title.startswith("references to studies included"):
            included |= {words(p) for p in refs.iter("pub-id")
                         if p.get("pub-id-type") == "pmid" and words(p).isdecimal()}
    if medline:
        kind = "ovid medline strategy"
    elif unlabelled:
        kind = "ovid-like lines, database not stated"
    elif len(heldout_dta.PUBMED_TAG.findall(text)) >= 3:
        kind = "pubmed syntax"
    elif SUPPLEMENT.search(text):
        kind = "points to a supplement"
    else:
        kind = "no strategy found"
    return {"kind": kind, "medline": medline, "included": sorted(included, key=int),
            "supplement_mentioned": bool(SUPPLEMENT.search(text))}


def fetch(pmcid, retries=3):
    request = urllib.request.Request(FULL_TEXT.format(pmcid),
                                     headers={"User-Agent": "allsearch/0.1"})
    problem = ""
    for attempt in range(retries):
        time.sleep(1)
        try:
            with urllib.request.urlopen(request, timeout=120) as reply:
                raw = reply.read(MAX_BYTES + 1)
            if len(raw) > MAX_BYTES:
                raise ValueError("article larger than the size limit")
            return raw
        except (OSError, TimeoutError) as error:
            problem = f"{type(error).__name__}: {error}"
            time.sleep(2 ** attempt)
    raise ValueError(f"full text unavailable: {problem}")


def sample(client, name):
    """The articles of one set, chosen by the protocol's rule."""
    found, cursor = [], None
    body = client._post({"query": SETS[name], "format": "json", "resultType": "lite",
                         "pageSize": europepmc.MOST})
    data = json.loads(body.decode("utf-8"))
    if data["hitCount"] > europepmc.MOST:
        raise ValueError(f"{name}: more articles than one request returns")
    for record in data["resultList"]["result"]:
        if record.get("pmcid") and record["pmcid"] != PILOT:
            found.append({"pmcid": record["pmcid"], "pmid": record.get("pmid", ""),
                          "year": record.get("pubYear", ""), "title": record.get("title", "")})
    found.sort(key=lambda r: hashlib.sha256(f"{SALT}:{r['pmcid']}".encode()).hexdigest())
    return found[:SAMPLE[name]], data["hitCount"]


def translate(lines):
    """('translated', lines read) or ('refused', reason), with the translator as it is."""
    try:
        read = inputs.strategy_lines("\n".join(lines))
        pubmed.translate(read)
    except (ValueError, RecursionError) as error:
        return "refused", str(error)
    return "translated", read


def examine(article, client):
    """One article: what it prints, and what Synthesis Search makes of it."""
    row = {k: article[k] for k in ("pmcid", "pmid", "year", "title")}
    try:
        found = read_article(fetch(article["pmcid"]))
    except (ValueError, ET.ParseError) as error:
        return dict(row, status="not read", reason=str(error))
    RAW.mkdir(parents=True, exist_ok=True)
    (RAW / f"{article['pmcid']}.json").write_text(
        json.dumps(found, indent=1, ensure_ascii=False), encoding="utf-8", newline="\n")
    row.update(status="read", kind=found["kind"], strategies=len(found["medline"]),
               supplement_mentioned=found["supplement_mentioned"],
               included=len(found["included"]))
    if not found["medline"]:
        return row
    lines = found["medline"][0]["lines"]
    outcome, detail = translate(lines)
    row.update(lines=len(lines), translation=outcome)
    if outcome == "refused":
        return dict(row, reason=detail)
    try:
        _, query, records, _, _ = headings.search(client, ovid.parse(detail))
        row["records"] = records
        if found["included"]:
            present = client.matching(None, found["included"])
            hit = client.matching(query, sorted(present, key=int))
            row.update(included_in_pubmed=len(present), included_found=len(hit))
    except (pubmed.Untranslatable, eutils.PubMedError) as error:
        row["run_problem"] = str(error)
    return row


def earlier(path):
    """Rows already finished, so that an interrupted run carries on."""
    if not path.exists():
        return {}
    saved = json.loads(path.read_text(encoding="utf-8"))
    return {r["pmcid"]: r for part in saved["sets"].values() for r in part["articles"]
            if r["status"] == "read" and "run_problem" not in r}


def summary(rows):
    read = [r for r in rows if r["status"] == "read"]
    ovid_rows = [r for r in read if r.get("translation")]
    ran = [r for r in ovid_rows if "records" in r]
    with_studies = [r for r in ran if r.get("included_in_pubmed")]
    return {
        "articles": len(rows), "read": len(read),
        "what_is_printed": dict(collections.Counter(r["kind"] for r in read).most_common()),
        "ovid_medline": len(ovid_rows),
        "translated": sum(r["translation"] == "translated" for r in ovid_rows),
        "ran": len(ran),
        "reviews_with_included_checked": len(with_studies),
        "included_in_pubmed": sum(r["included_in_pubmed"] for r in with_studies),
        "included_found": sum(r["included_found"] for r in with_studies),
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--budget", type=int, default=800)
    parser.add_argument("--out", type=Path, default=OUT)
    args = parser.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    try:
        client, other = eutils.PubMed(budget=args.budget), europepmc.EuropePMC()
        result = {"run_at": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
                  "code_commit": fidelity.code_commit(), "sets": {}}
        done = earlier(args.out)
        chosen = {name: sample(other, name) for name in SETS}
        for name, (articles, matching) in chosen.items():
            rows = []
            for article in articles:
                rows.append(done.get(article["pmcid"]) or examine(article, client))
                r = rows[-1]
                print(name, r["pmcid"], r["status"], r.get("kind", ""), r.get("translation", ""),
                      r.get("reason", "")[:90], flush=True)
                result["sets"][name] = {"matching": matching, "summary": summary(rows),
                                        "articles": rows}
                args.out.parent.mkdir(parents=True, exist_ok=True)
                args.out.write_text(json.dumps(result, indent=1, ensure_ascii=False) + "\n",
                                    encoding="utf-8", newline="\n")
    except (ValueError, RuntimeError, OSError, KeyError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    for name, part in result["sets"].items():
        print(name, part["matching"], json.dumps(part["summary"]))
    print("requests", client.used, other.used)
    return 0


if __name__ == "__main__":
    sys.exit(main())
