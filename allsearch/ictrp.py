"""Trials from a file a person exported from the WHO ICTRP search portal.

ICTRP gathers ChiCTR, ISRCTN, the EU registers and others, and offers no free
interface. So the file is the route: search on the portal, export XML, load it here.
Nothing is collected from WHO or any register by this program.

WHO's terms, read 2026-12-01: name the source as WHO ICTRP, keep the data current,
show the date WHO processed them, no marketing or commercial use. Names, addresses
and other contact details of people are never read.
"""
import datetime as dt
import hashlib
import re
import xml.etree.ElementTree as ET

from . import eutils

SITE = "https://trialsearch.who.int/"
ROOT_TAG = "Trials_downloaded_from_ICTRP"
PATTERN = "ICTRP-Results*.xml"  # the portal's file name, and a browser's numbered copies
MAX_BYTES = 100_000_000
STALE_DAYS = 7  # WHO's terms say the database is updated weekly
BATCH = 100  # trial numbers per PubMed request
ID_LIMIT = 10_000


class IctrpError(ValueError):
    pass


def _text(trial, tag):
    return " ".join((trial.findtext(tag) or "").split())


def _day(text):
    if re.fullmatch(r"\d{8}", text):
        return f"{text[:4]}-{text[4:6]}-{text[6:]}"
    return text


def _record(trial, number):
    ident, register = _text(trial, "TrialID"), _text(trial, "Source_Register")
    if not ident or not register:
        raise IctrpError(f"record {number} has no trial number or no register name")
    url = _text(trial, "web_address")
    return {
        "id": ident, "register": register,
        "title": _text(trial, "Public_title") or _text(trial, "Scientific_title"),
        "url": url if re.match(r"https?://", url, re.IGNORECASE) else "",
        "status": _text(trial, "Recruitment_Status"),
        "registered": _day(_text(trial, "Date_registration3")),
        "processed": _text(trial, "Last_Refreshed_on"),
        "type": _text(trial, "Study_type"), "size": _text(trial, "Target_size"),
        "countries": _text(trial, "Countries"),
        "other_ids": [p.strip() for p in _text(trial, "Secondary_ID").split(";") if p.strip()],
        "has_results": _text(trial, "results_yes_no").lower() == "yes"
                       or bool(_text(trial, "results_url_link")),
    }


EU = re.compile(r"(?<!\d)(\d{4}-\d{6}-\d{2})(?!\d)")  # EudraCT and EU CT numbers
NAMED = re.compile(r"(?<![A-Za-z])(NCT\d{8}|ISRCTN\d{8})(?!\d)", re.IGNORECASE)


def key(number):
    """One form of a register's number, however it is written.

    "CTIS2024-513719-28-00", "EU CT 2024-513719-28-00" and "2024-513719-28" are one.
    """
    found = EU.search(number) or NAMED.search(number)
    if found:
        return found.group(1).upper()
    number = re.sub(r"^JPRN-", "", number.strip(), flags=re.IGNORECASE)
    return re.sub(r"^ChiCTR-(?=\d{10}$)", "ChiCTR", number, flags=re.IGNORECASE).upper()


def joined(records):
    """[(records of one trial, [why they were joined])], in the order first seen.

    Records join only when they carry the same register number, or when one lists
    another's number among its other IDs. Titles, sizes and sponsors are never used.
    """
    parent = list(range(len(records)))

    def top(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    why, owners = [], {}
    for i, record in enumerate(records):
        owners.setdefault(key(record["id"]), []).append(i)
    for same in owners.values():
        for i in same[1:]:
            first, here = records[same[0]]["id"], records[i]["id"]
            if here != first:  # the same number written the same way needs no reason
                why.append((i, f"{here} and {first} are one number"))
            parent[top(i)] = top(same[0])
    for i, record in enumerate(records):
        for other in record.get("other_ids", ()):
            for j in owners.get(key(other), ()):
                if key(records[j]["id"]) != key(record["id"]):
                    why.append((i, f"{record['id']} lists {other}"))
                    parent[top(i)] = top(j)
    groups = {}
    for i, record in enumerate(records):
        groups.setdefault(top(i), ([], []))[0].append(record)
    for i, reason in why:
        if reason not in groups[top(i)][1]:
            groups[top(i)][1].append(reason)
    return list(groups.values())


def parse(data):
    """{exported, trials} from the bytes of an export. Fails closed."""
    if len(data) > MAX_BYTES:
        raise IctrpError("the file is too large to be an ICTRP export")
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError as error:
        raise IctrpError("the file is not UTF-8 text, as ICTRP exports are") from error
    if re.search(r"<!(DOCTYPE|ENTITY)", text, re.IGNORECASE):
        raise IctrpError("the file declares a document type, which an export never does")
    try:
        root = ET.fromstring(text.encode("utf-8"))
    except ET.ParseError as error:
        raise IctrpError(f"the file is not readable XML ({error}); export it again") from error
    if root.tag != ROOT_TAG or any(child.tag != "Trial" for child in root):
        raise IctrpError("this is not an XML export from the WHO ICTRP search portal")
    if not len(root):
        raise IctrpError("the export holds no trials")
    trials = [_record(trial, number) for number, trial in enumerate(root, 1)]
    for group, _ in joined(trials):
        for trial in group:
            trial["same_as"] = sorted({other["id"] for other in group} - {trial["id"]})
    exported = {_text(trial, "Export_date") for trial in root}
    return {"exported": exported.pop() if len(exported) == 1 else "", "trials": trials,
            "sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data)}


def age(exported, today=None):
    """Days since the export, or None if its date cannot be read."""
    try:
        made = dt.datetime.strptime(exported[:10], "%m/%d/%Y").date()
    except ValueError:
        return None
    return ((today or dt.date.today()) - made).days


def pubmed_number(ident):
    """The trial number as PubMed would carry it."""
    ident = re.sub(r"^(JPRN-|CTIS(?=\d{4}-))", "", ident.strip(), flags=re.IGNORECASE)
    found = re.fullmatch(r"EUCTR(\d{4}-\d{6}-\d{2})(-.*)?", ident, flags=re.IGNORECASE)
    return found.group(1) if found else ident


def _forms(number):
    """The number, and the hyphenated form some PubMed records give a ChiCTR number."""
    old = re.fullmatch(r"ChiCTR(\d{10})", number, flags=re.IGNORECASE)
    return [number, f"ChiCTR-{old.group(1)}"] if old else [number]


def papers(client, trials):
    """{trial id: [PubMed records that carry its number as a secondary source ID]}.

    Nothing is matched on titles or text. An empty list does not mean unpublished.
    """
    wanted = {}
    for trial in trials:
        for number in _forms(pubmed_number(trial["id"])):
            if re.fullmatch(r"[A-Za-z0-9./_-]{6,60}", number):  # safe inside a PubMed term
                wanted.setdefault(number.upper(), []).append(trial["id"])
    numbers, carrying = sorted(wanted), set()
    for start in range(0, len(numbers), BATCH):
        term = " OR ".join(f'"{n}"[si]' for n in numbers[start:start + BATCH])
        count, ids = client.search(term, retmax=ID_LIMIT)
        if count != len(ids):
            raise eutils.PubMedError("too many papers carry these trial numbers to list")
        carrying.update(ids)
    records = client.describe(sorted(carrying, key=int)) if carrying else {}
    out = {trial["id"]: [] for trial in trials}
    for pmid in sorted(records, key=int, reverse=True):
        named = {i for n in records[pmid]["registry_ids"] for i in wanted.get(n, ())}
        for ident in named:
            out[ident].append({"pmid": pmid, "title": records[pmid]["title"],
                               "year": records[pmid]["year"]})
    return out
