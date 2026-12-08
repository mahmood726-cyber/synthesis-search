"""A receipt of what a run read, sent and found, to keep or cite.

It shows that this input, with this fingerprint, was read this way at this time. It is
NOT a signature and proves nothing about who made it or what else was searched: anyone
can write one. No local file path and no contact detail is in it.
"""
import base64
import datetime as dt
import hashlib
import json
from html import escape

SCHEMA = "allsearch-receipt-1"
NOT_PROOF = ("This receipt is not a signature and is not proof. A fingerprint only shows a "
             "file has not changed since it was read here: not that the file is genuine, that "
             "the search was good, or that no other search was made or file left out. Anyone "
             "can write a receipt.")
NOTE = NOT_PROOF + " Registers are joined on recorded numbers only."
NOT_SEARCHED = ("Not searched by this run: other registers and databases, regional "
                "databases, and any source not named in this receipt.")
MAX_BYTES = 1_500_000  # browsers limit a data: link; larger lists are left out, and it says so


def _who(name, export):
    registers = {}
    for trial in export["trials"]:
        registers[trial["register"]] = registers.get(trial["register"], 0) + 1
    out = {"file_name": name, "bytes": export["bytes"], "sha256": export["sha256"],
           "exported": export["exported"], "records": len(export["trials"]),
           "registers": dict(sorted(registers.items(), key=lambda r: (-r[1], r[0])))}
    for field in ("distinct", "skipped", "cleaned", "linked_missing", "repeated", "files"):
        if field in export:
            out[field] = export[field]
    return out


def _listing(trials):
    """Merged trials, as merge.build made them."""
    return [{"numbers": [{"id": r["id"], "register": r.get("register", "ClinicalTrials.gov"),
                          "source": r["source"], "status": r.get("status", ""),
                          "registered": r.get("registered", ""),
                          "processed": r.get("processed", "")} for r in t["records"]],
             "joined_because": t["why"],
             "related_not_joined": sorted({i for r in t["records"] for i in r.get("related", ())}),
             "group": t["group"],
             "papers": [{"pmid": p, "retrieved": p in t["retrieved"],
                         "linked_because": sorted(t["evidence"][p])} for p in t["papers"]]}
            for t in trials]


def build(now=None, search=None, ctgov=None, who=None, trials=None, words="",
          ctgov_error="", asked=False, isrctn=None, isrctn_error="", isrctn_asked=False,
          portal=("", ""), ctis=None, ctis_error="", ctis_asked=False, euctr=None,
          euctr_error="", euctr_asked=False):
    """The receipt as a dict. who: (file name, parsed export); trials: merged list.

    asked: ClinicalTrials.gov was asked for; if it gave nothing, ctgov_error says why.
    """
    now = now or dt.datetime.now(dt.timezone.utc)
    out = {"schema": SCHEMA, "created_utc": now.strftime("%Y-%m-%d %H:%M:%S"),
           "not_proof": NOT_PROOF, "note": NOTE, "not_searched": NOT_SEARCHED}
    if search:
        out["pubmed"] = {"query": search["query"], "records": search["records"],
                         "requests": search["requests"], "run_at": search["run_at"],
                         "receipt": search["receipt"]}
    if ctgov:
        out["clinicaltrials_gov"] = {
            "sent": ctgov["sent"], "data_timestamp": ctgov["data_timestamp"],
            "trials_taken": len(ctgov["trials"]), "trials_reported": ctgov["total"]}
    elif asked:
        out["clinicaltrials_gov"] = {"failed": ctgov_error or "no answer was recorded"}
    if isrctn:
        out["isrctn"] = isrctn
    elif isrctn_asked:
        out["isrctn"] = {"failed": isrctn_error or "no answer was recorded"}
    if ctis:
        out["ctis"] = ctis
    elif ctis_asked:
        out["ctis"] = {"failed": ctis_error or "no answer was recorded"}
    if euctr:
        out["eu_clinical_trials_register"] = euctr
    elif euctr_asked:
        out["eu_clinical_trials_register"] = {"failed": euctr_error or "no answer was recorded"}
    if words.strip():
        out["europe_pmc_words"] = words.strip()
    if who:
        out["who_ictrp_export"] = _who(*who)
        if portal and (portal[0] or portal[1]):
            out["who_portal_search_as_typed_by_user"] = {
                "words": portal[0], "date": portal[1],
                "note": "the words are as typed by the user before searching WHO's portal "
                        "and the date is the day the file was captured or typed; not checked: "
                        "WHO's portal cannot be observed by Synthesis Search"}
    if trials is not None:
        out["trials"] = _listing(trials)
    return out


def encode(receipt):
    """(bytes, SHA-256) of the file as it will be saved."""
    data = json.dumps(receipt, indent=1, ensure_ascii=False, sort_keys=True).encode("utf-8")
    if len(data) > MAX_BYTES and "trials" in receipt:
        shorter = {k: v for k, v in receipt.items() if k != "trials"}
        shorter["trials_left_out"] = (f"{len(receipt['trials']):,} trials: the list was too "
                                      "large to hold in this file")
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
    left_out = ("<p class='card warn'>The trial list was too large for the receipt file and "
                "is left out of it.</p>" if "trials" in receipt and b'"trials_left_out"' in data
                else "")
    return ("<div class='card'><p><b>Receipt: not a signature, not proof.</b> It records what "
            f"this run read, sent and found, and when. <a download='synthesis-search-receipt-{day}"
            f".json' href='{link}'>Download the receipt ({len(data):,} bytes)</a></p>"
            f"{file_line}{left_out}<p class='mut'>Fingerprint (SHA-256; it shows only that the file is unchanged) <code>{digest}</code>. "
            f"{escape(NOTE)}</p></div>")
