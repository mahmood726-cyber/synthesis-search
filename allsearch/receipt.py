"""A receipt of what a run read, sent and found, to keep or cite.

It shows that this input, with this fingerprint, was read this way at this time. It is
not a signature and proves nothing about who made it or what else was searched: anyone
can write one. No local file path is in it.
"""
import base64
import datetime as dt
import hashlib
import json
from html import escape

SCHEMA = "allsearch-receipt-1"
NOTE = ("A fingerprint shows a file has not changed since it was read here. It does not show "
        "the file is genuine, that the search was good, or that no other search was made. "
        "Registers joined on recorded numbers only.")
MAX_BYTES = 8_000_000  # larger lists are left out of the file, and the file says so


def _who(name, export):
    registers = {}
    for trial in export["trials"]:
        registers[trial["register"]] = registers.get(trial["register"], 0) + 1
    return {"file_name": name, "bytes": export["bytes"], "sha256": export["sha256"],
            "exported": export["exported"], "records": len(export["trials"]),
            "registers": dict(sorted(registers.items(), key=lambda r: (-r[1], r[0])))}


def _listing(trials):
    """Merged trials, as merge.build made them."""
    return [{"numbers": [{"id": r["id"], "register": r.get("register", "ClinicalTrials.gov"),
                          "source": r["source"]} for r in t["records"]],
             "joined_because": t["why"], "group": t["group"],
             "papers": [{"pmid": p, "retrieved": p in t["retrieved"],
                         "linked_because": sorted(t["evidence"][p])} for p in t["papers"]]}
            for t in trials]


def build(now=None, search=None, ctgov=None, who=None, trials=None, words=""):
    """The receipt as a dict. who: (file name, parsed export); trials: merged list."""
    now = now or dt.datetime.now(dt.timezone.utc)
    out = {"schema": SCHEMA, "created_utc": now.strftime("%Y-%m-%d %H:%M:%S"), "note": NOTE}
    if search:
        out["pubmed"] = {"query": search["query"], "records": search["records"],
                         "requests": search["requests"], "run_at": search["run_at"],
                         "receipt": search["receipt"]}
    if ctgov:
        out["clinicaltrials_gov"] = {
            "sent": ctgov["sent"], "data_timestamp": ctgov["data_timestamp"],
            "trials_taken": len(ctgov["trials"]), "trials_reported": ctgov["total"]}
    if words.strip():
        out["europe_pmc_words"] = words.strip()
    if who:
        out["who_ictrp_export"] = _who(*who)
    if trials is not None:
        out["trials"] = _listing(trials)
    return out


def encode(receipt):
    """(bytes, SHA-256) of the file as it will be saved."""
    data = json.dumps(receipt, indent=1, ensure_ascii=False, sort_keys=True).encode("utf-8")
    if len(data) > MAX_BYTES and "trials" in receipt:
        shorter = {k: v for k, v in receipt.items() if k != "trials"}
        shorter["trials_left_out"] = f"{len(receipt['trials'])} trials: the list was too large"
        data = json.dumps(shorter, indent=1, ensure_ascii=False, sort_keys=True).encode("utf-8")
    return data, hashlib.sha256(data).hexdigest()


def card(receipt):
    """HTML: a download link that needs no script, and the file's fingerprint."""
    data, digest = encode(receipt)
    day = receipt["created_utc"][:10]
    link = ("data:application/json;base64," + base64.b64encode(data).decode("ascii"))
    who = receipt.get("who_ictrp_export")
    file_line = (f"<p class='mut'>WHO file {escape(who['file_name'])}: SHA-256 "
                 f"<code>{escape(who['sha256'])}</code></p>" if who else "")
    return ("<div class='card'><p><b>Receipt.</b> What this run read, sent and found, with the "
            f"time. <a download='allsearch-receipt-{day}.json' href='{link}'>Download the "
            f"receipt ({len(data):,} bytes)</a></p>{file_line}"
            f"<p class='mut'>Receipt SHA-256 <code>{digest}</code>. {escape(NOTE)}</p></div>")
