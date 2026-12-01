"""Trials from a file a person exported from the WHO ICTRP search portal.

ICTRP gathers ChiCTR, ISRCTN, the EU registers and others, and offers no free
interface. So the file is the route: search on the portal, export XML, load it here.
Nothing is collected from WHO or any register by this program.

WHO's terms, read 2026-12-01: name the source as WHO ICTRP, keep the data current,
show the date WHO processed them, no marketing or commercial use. The whole file is
read to parse it, but only the fields listed in `_record` are kept: names, e-mail
addresses, telephone numbers and addresses of people are not kept, shown or saved.
"""
import datetime as dt
import hashlib
import re
import xml.etree.ElementTree as ET
import xml.parsers.expat as expat

from . import eutils

SITE = "https://trialsearch.who.int/"
ROOT_TAG = "Trials_downloaded_from_ICTRP"
PATTERN = "ICTRP-Results*.xml"  # the portal's file name, and a browser's numbered copies
MAX_BYTES = 60_000_000
STALE_DAYS = 7  # WHO's terms say the database is updated weekly
BATCH = 100  # trial numbers per PubMed request
ID_LIMIT = 10_000
SAFE_NUMBER = re.compile(r"[A-Za-z0-9./_-]{6,60}")  # safe inside a PubMed term
ILLEGAL = re.compile("[\x00-\x08\x0b\x0c\x0e-\x1f￾￿]")  # not allowed in XML text
WHO_ICTRP = "WHO ICTRP export"


class IctrpError(ValueError):
    pass


def _text(trial, tag):
    return " ".join((trial.findtext(tag) or "").split())


def _day(text):
    if re.fullmatch(r"\d{8}", text):
        return f"{text[:4]}-{text[4:6]}-{text[6:]}"
    return text


def _record(trial):
    """The fields kept from one record, or None if it has no number or register."""
    ident, register = _text(trial, "TrialID"), _text(trial, "Source_Register")
    if not ident or not register:
        return None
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
        "other_records": _text(trial, "other_records").lower() == "yes",
        "has_results": _text(trial, "results_yes_no").lower() == "yes"
                       or any(_text(trial, tag) for tag in
                              ("results_url_link", "results_date_posted", "results_summary")),
    }


# ---- register numbers -------------------------------------------------------

_TRAILING = re.compile(r"\s*[\[(].*[\])]\s*$")
_EU = re.compile(r"(?:(?:EUCTR|CTIS|EU\s?CT|EUDRACT)(?:\s?(?:NUMBER|NO\.?))?[\s:#-]*)?"
                 r"(\d{4}-\d{6}-\d{2})(?:-(\d{2}|[A-Z]{2}|3RD))?", re.IGNORECASE)


def parts(number):
    """(key, ending): one form of a register's number, and a CTIS ending if it has one.

    Only a whole number is read, with a known prefix and trailing bracketed text allowed:
    "CTIS2024-513719-28-00", "EU CT 2024-513719-28-00" and "2024-513719-28" share the key
    2024-513719-28; the ending "-00" tells different CTIS numbers apart. A number inside
    other words ("Extension of NCT01111111") is not a number here.
    """
    text = _TRAILING.sub("", " ".join(number.split())).strip(" .;,")
    country = re.fullmatch(r"EUCTR(\d{4}-\d{6}-\d{2})-\S.*", text, re.IGNORECASE)
    if country:  # an EudraCT number with a country, "3rd" or "Outside-EU/EEA" ending
        return country.group(1), ""
    named = re.fullmatch(r"(NCT|ISRCTN)\s?(\d{8})", text, re.IGNORECASE)
    if named:
        return named.group(1).upper() + named.group(2), ""
    eu = _EU.fullmatch(text)
    if eu:
        end = (eu.group(2) or "").upper()
        return eu.group(1), (f"-{end}" if end.isdigit() else "")
    text = re.sub(r"^JPRN-", "", text, flags=re.IGNORECASE)
    chictr = re.fullmatch(r"ChiCTR-?(\d{10})", text, re.IGNORECASE)
    if chictr:
        return "CHICTR" + chictr.group(1), ""
    ctri = re.fullmatch(r"CTRI/(\d{4})/(\d{2,3})/(\d{1,6})", text, re.IGNORECASE)
    if ctri:
        return f"CTRI/{ctri.group(1)}/{ctri.group(2)}/{int(ctri.group(3)):06d}", ""
    return text.upper(), ""


def key(number):
    """The number in one form, however it is written (see `parts`)."""
    return parts(number)[0]


def same_number(a, b):
    """Do two parts() describe one number? A missing CTIS ending matches any ending."""
    return a[0] == b[0] and (a[1] == b[1] or not a[1] or not b[1])


def joined(records):
    """[(records of one trial, [why they were joined])], in the order first seen.

    Records join only when they carry the same register number, or when one lists
    another's whole number among its other IDs. Titles, sizes and sponsors are never
    used. A trial is registered once in a register, so two different numbers of one
    register are never joined, however they are linked; such a link is kept as `related`
    on each record, and the records stay separate trials.
    """
    own = [parts(r["id"]) for r in records]
    parent = list(range(len(records)))
    slots = [{(records[i]["register"], own[i])} for i in range(len(records))]

    def top(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    def clash(a, b):
        registers = {}
        for register, number in slots[a] | slots[b]:
            registers.setdefault(register, set()).add(number)
        return any(len(numbers) > 1 for numbers in registers.values())

    def merge(i, j):
        a, b = top(i), top(j)
        parent[b] = a
        slots[a] |= slots[b]

    owners = {}
    for i, number in enumerate(own):
        owners.setdefault(number[0], []).append(i)
    why, related = [], {}
    for same in owners.values():
        for n, i in enumerate(same):
            for j in same[:n]:
                if same_number(own[i], own[j]) and top(i) != top(j) and not clash(i, j):
                    merge(i, j)
                    if records[i]["id"] != records[j]["id"]:  # written the same way: no reason
                        why.append((i, f"{records[i]['id']} and {records[j]['id']} are one number"))
    for i, record in enumerate(records):
        for other in record.get("other_ids", ()):
            number = parts(other)
            for j in owners.get(number[0], ()):
                if j == i or not same_number(number, own[j]) or top(i) == top(j):
                    continue
                if clash(i, j):
                    related.setdefault(i, set()).add(records[j]["id"])
                    related.setdefault(j, set()).add(records[i]["id"])
                else:
                    merge(i, j)
                    why.append((i, f"{record['id']} lists {other}"))
    groups = {}
    for i, record in enumerate(records):
        groups.setdefault(top(i), ([], []))[0].append(record)
    for i, reason in why:
        if reason not in groups[top(i)][1]:
            groups[top(i)][1].append(reason)
    for i, record in enumerate(records):
        inside = {r["id"] for r in groups[top(i)][0]}
        record["related"] = sorted(related.get(i, set()) - inside)
    return list(groups.values())


# ---- the file ---------------------------------------------------------------

def _root(text):
    """The root element. A document type or entity is refused, whatever its spelling."""
    def refuse(*args):
        raise IctrpError("the file declares a document type, which an export never does")

    data = text.encode("utf-8")
    checker = expat.ParserCreate()
    checker.StartDoctypeDeclHandler = refuse
    checker.EntityDeclHandler = refuse
    try:
        checker.Parse(data, True)
        return ET.fromstring(data)
    except (expat.ExpatError, ET.ParseError) as error:
        raise IctrpError(f"the file is not readable XML ({error}); export it again") from error


def parse(data):
    """{exported, trials, distinct, sha256, bytes, skipped, cleaned, linked_missing} from the bytes of
    an export. Fails closed on a file that is not an export; a record without a number or
    register is skipped and counted."""
    if len(data) > MAX_BYTES:
        raise IctrpError("the file is too large to be an ICTRP export")
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError as error:
        raise IctrpError("the file is not UTF-8 text, as ICTRP exports are") from error
    if not text.lstrip().startswith("<"):
        raise IctrpError("this does not look like XML (is it the CSV export?): on the "
                         "portal press Export results to XML, then Export all trials to XML")
    text, cleaned = ILLEGAL.subn("", text)
    root = _root(text)
    if root.tag != ROOT_TAG or any(child.tag != "Trial" for child in root):
        raise IctrpError("this is not an XML export from the WHO ICTRP search portal")
    if not len(root):
        raise IctrpError("the export holds no trials")
    kept = [(_record(trial), trial) for trial in root]
    trials = [record for record, _ in kept if record]
    if not trials:
        raise IctrpError("none of the records has a trial number and a register name")
    groups = joined(trials)
    for group, _ in groups:
        for trial in group:
            trial["same_as"] = sorted({other["id"] for other in group} - {trial["id"]})
    exported = {_text(trial, "Export_date") for _, trial in kept} - {""}
    return {"exported": exported.pop() if len(exported) == 1 else "", "trials": trials,
            "sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data),
            "skipped": len(kept) - len(trials), "cleaned": cleaned, "distinct": len(groups),
            "linked_missing": sum(t["other_records"] and not t["same_as"] and not t["related"]
                                  for t in trials)}


def age(exported, today=None):
    """Days since the export (negative if the date lies ahead), or None if unreadable.

    The portal writes month/day/year with a time: 1 December 2026 reads 12/01/2026.
    """
    try:
        made = dt.datetime.strptime(exported[:10], "%m/%d/%Y").date()
    except ValueError:
        return None
    return ((today or dt.date.today()) - made).days


def _when(text):
    """A date as WHO writes it in a record ("31 August 2026"), or None."""
    for form in ("%d %B %Y", "%B %d, %Y", "%Y-%m-%d"):
        try:
            return dt.datetime.strptime(text.strip(), form).date()
        except ValueError:
            continue
    return None


def combine(named):
    """One export from several: [(file name, parsed export)].

    A record held by two files (same register and number) is kept once, the one WHO
    processed later; how many were repeated is counted. The export date is the oldest of
    the files, so the age warning is not hidden by a fresh file next to a stale one.
    """
    seen, trials, repeated = {}, [], 0
    for _, export in named:
        for trial in export["trials"]:
            key_ = (trial["register"].upper(), trial["id"].upper())
            if key_ in seen:
                repeated += 1
                old = trials[seen[key_]]
                if (_when(trial["processed"]) or dt.date.min) > (_when(old["processed"]) or dt.date.min):
                    trials[seen[key_]] = dict(trial)
                continue
            seen[key_] = len(trials)
            trials.append(dict(trial))
    groups = joined(trials)
    for group, _ in groups:
        for trial in group:
            trial["same_as"] = sorted({other["id"] for other in group} - {trial["id"]})
    dates = []
    for _, export in named:
        try:
            dates.append((dt.datetime.strptime(export["exported"][:10], "%m/%d/%Y"), export["exported"]))
        except ValueError:
            dates.append((dt.datetime.max, ""))
    digest = named[0][1]["sha256"] if len(named) == 1 else hashlib.sha256(
        "\n".join(sorted(e["sha256"] for _, e in named)).encode()).hexdigest()
    return {
        "exported": min(dates)[1] if dates else "", "trials": trials, "distinct": len(groups),
        "sha256": digest, "bytes": sum(e["bytes"] for _, e in named),
        "skipped": sum(e["skipped"] for _, e in named),
        "cleaned": sum(e["cleaned"] for _, e in named), "repeated": repeated,
        "linked_missing": sum(t["other_records"] and not t["same_as"] and not t["related"]
                              for t in trials),
        "files": [{"file_name": name, "sha256": e["sha256"], "bytes": e["bytes"],
                   "exported": e["exported"], "records": len(e["trials"])}
                  for name, e in named]}


def _when(text):
    """A date as WHO writes it in a record ("31 August 2026"), or None."""
    for form in ("%d %B %Y", "%B %d, %Y", "%Y-%m-%d"):
        try:
            return dt.datetime.strptime(text.strip(), form).date()
        except ValueError:
            continue
    return None


def combine(named):
    """One export from several: [(file name, parsed export)].

    A record held by two files (same register and number) is kept once, the one WHO
    processed later; how many were repeated is counted. The export date is the oldest of
    the files, so the age warning is not hidden by a fresh file next to a stale one.
    """
    seen, trials, repeated = {}, [], 0
    for _, export in named:
        for trial in export["trials"]:
            key_ = (trial["register"].upper(), trial["id"].upper())
            if key_ in seen:
                repeated += 1
                old = trials[seen[key_]]
                if (_when(trial["processed"]) or dt.date.min) > (_when(old["processed"]) or dt.date.min):
                    trials[seen[key_]] = dict(trial)
                continue
            seen[key_] = len(trials)
            trials.append(dict(trial))
    groups = joined(trials)
    for group, _ in groups:
        for trial in group:
            trial["same_as"] = sorted({other["id"] for other in group} - {trial["id"]})
    dates = []
    for _, export in named:
        try:
            dates.append((dt.datetime.strptime(export["exported"][:10], "%m/%d/%Y"), export["exported"]))
        except ValueError:
            dates.append((dt.datetime.max, ""))
    digest = named[0][1]["sha256"] if len(named) == 1 else hashlib.sha256(
        "\n".join(sorted(e["sha256"] for _, e in named)).encode()).hexdigest()
    return {
        "exported": min(dates)[1] if dates else "", "trials": trials, "distinct": len(groups),
        "sha256": digest, "bytes": sum(e["bytes"] for _, e in named),
        "skipped": sum(e["skipped"] for _, e in named),
        "cleaned": sum(e["cleaned"] for _, e in named), "repeated": repeated,
        "linked_missing": sum(t["other_records"] and not t["same_as"] and not t["related"]
                              for t in trials),
        "files": [{"file_name": name, "sha256": e["sha256"], "bytes": e["bytes"],
                   "exported": e["exported"], "records": len(e["trials"])}
                  for name, e in named]}


def pubmed_number(ident):
    """The trial number as PubMed would carry it."""
    ident = re.sub(r"^(JPRN-|CTIS(?=\d{4}-))", "", " ".join(ident.split()),
                   flags=re.IGNORECASE)
    ident = re.sub(r"^(NCT|ISRCTN)\s(?=\d)", r"\1", ident, flags=re.IGNORECASE)
    found = re.fullmatch(r"EUCTR(\d{4}-\d{6}-\d{2})(-.*)?", ident, flags=re.IGNORECASE)
    return found.group(1) if found else ident


def _forms(number):
    """The number, and the hyphenated form some PubMed records give a ChiCTR number."""
    old = re.fullmatch(r"ChiCTR(\d{10})", number, flags=re.IGNORECASE)
    return [number, f"ChiCTR-{old.group(1)}"] if old else [number]


def unsearchable(trials):
    """Trial numbers that cannot be looked up in PubMed, so are not 'not found'."""
    return [t["id"] for t in trials if not SAFE_NUMBER.fullmatch(pubmed_number(t["id"]))]


def papers(client, trials):
    """{trial id: [PubMed records that carry its number as a secondary source ID]}.

    Nothing is matched on titles or text. An empty list does not mean unpublished.
    """
    wanted = {}
    for trial in trials:
        for number in _forms(pubmed_number(trial["id"])):
            if SAFE_NUMBER.fullmatch(number):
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
