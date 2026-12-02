"""Rewrite the measured part of docs/openalex-comparison.md from the saved reports.

    python scripts/openalex_report.py

Reads reports/openalex-api.json (OpenAlex), reports/openalex-allsearch.json (AllSearch),
data/raw/openalex-sample.json and data/raw/openalex/openalex-pasted.json.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]

import openalex_run  # noqa: E402

DOC = ROOT / "docs" / "openalex-comparison.md"
MARK = "## Why the first route stopped"


def load(path):
    return json.loads((ROOT / path).read_text("utf-8"))


def build():
    api = load("reports/openalex-api.json")
    ours = {r["id"]: r for r in load("reports/openalex-allsearch.json")["strategies"]}
    sample = {r["id"]: r for r in load("data/raw/openalex-sample.json")}
    pasted = load("data/raw/openalex/openalex-pasted.json")
    rows = api["strategies"]
    done = {r["id"] for r in rows if "passes" in r}
    waiting = [t for t, p in pasted.items() if t not in done and t not in
               {r["id"] for r in rows if "unmeasured" in r}]
    unmeasured = {r["id"]: r["unmeasured"] for r in rows if "unmeasured" in r}
    missing = [t for t in ours if t not in pasted]
    translated = [r for r in rows if r.get("translated")]
    theirs = sum(r.get("passes", False) for r in rows)
    same = sum(ours[t]["passes"] for t in done)
    most = theirs + len(ours) - len(done)
    share_fail = sum(not share_ok(r, sample) for r in translated)
    with_included = [r for r in translated if r["included"]]
    oa_all = sum(r["included_found"] == r["included"] for r in with_included)
    as_all = sum(ours[r["id"]].get("included_found") == ours[r["id"]].get("included")
                 for r in with_included if ours[r["id"]]["translated"])
    as_translated = sum(ours[r["id"]]["translated"] for r in with_included)
    as_translated_all = sum(ours[t]["translated"] for t in done)

    table = []
    for r in rows:
        o = ours[r["id"]]
        a = "refused" if not o["translated"] else (
            f"{o['share']:.2%}, {o['widening']:.2f}x, {'pass' if o['passes'] else 'fail'}")
        a_inc = (f"{o['included_found']}/{o['included']}" if o["translated"] else "")
        if "unmeasured" in r:
            table.append(f"| {r['id']} | unmeasured | | | | | {a_inc} | {a} |")
        elif not r["translated"]:
            table.append(f"| {r['id']} | not translated | | | | fail | {a_inc} | {a} |")
        else:
            mark = ("pass (undecided share)" if r["undecided"] else
                    "pass" if r["passes"] else "fail")
            table.append(f"| {r['id']} | {r['held']}/{r['sampled']} | "
                         f"{r['retrieved']}/{r['sampled']} | {r['included_found']}/"
                         f"{r['included']} | {r['widening']:.2f} | {mark} | {a_inc} | {a} |")
    dates = sorted({d for r in rows for d in r.get("counted_on", ())})
    parts = [
        f"**{len(done)} of 20 measured. Under the protocol's rule OpenAlex passed {theirs} of "
        f"the {len(done)} and AllSearch {same} of the same {len(done)}** (OpenAlex can reach "
        f"at most {most} of 20). This is "
        "a decision aid, **not a ranking of the two tools**.",
        "How to read it:",
        "- The pass rule (at least 99% of the MEDLINE-derived original records, at most twice "
        "as many records) was written by this project. AllSearch was developed on these "
        "strategies and searches the database the originals came from, so the rule and the "
        "originals both favour it.",
        f"- OpenAlex retrieved **every included study in {oa_all} of {len(with_included)}** "
        f"translated strategies that have included studies; AllSearch did so in {as_all} of "
        f"the {as_translated} of those it translated (AllSearch refused to translate the "
        f"rest, so the two denominators differ: read the numbers together, and note that "
        f"AllSearch refused {len(done) - as_translated_all} of {len(done)} strategies). "
        "Included studies lie inside the original results, so this favours neither tool by "
        "construction.",
        f"- {share_fail} of {len(translated)} OpenAlex translations fail on the share of "
        "original records alone. OpenAlex says it searches subject headings as words, which "
        "is a likely cause; that was not tested.",
        "- The records limit counts every OpenAlex work, with or without a PubMed ID, so it "
        "partly measures what each database holds, not the translation.",
        "- OpenAlex's share is estimated from 100 sampled records; AllSearch's is exact. "
        "A share of 96 to 99 of 100 is counted as a pass for OpenAlex.",
        "- The 20 are the first by a fixed hash among 70 strategies already seen. The "
        "queries were copied from the page address after pasting each strategy; each was "
        "checked only for resembling its own strategy.",
    ]
    if waiting:
        parts.append(f"Translated but not yet counted: {', '.join(waiting)}.")
    if unmeasured:
        parts.append("**Not measured:** " + "; ".join(f"{t} ({why})" for t, why in
                                                       unmeasured.items()) + ".")
    if missing:
        parts.append(f"**Not measured: {', '.join(missing)}.** The browser tool could not "
                     "verify the site's safety category on its results page (tried three "
                     "times; a very long page address is a possible cause, not shown). It "
                     "is not counted as a failure of OpenAlex.")
    if dates:
        parts.append("Counts were taken on: " + ", ".join(dates) + ". OpenAlex changes "
                     "daily, so counts from different days are not exactly comparable.")
    section = f"""## Measured by the second route

The strategy was pasted into the website's search box by the assistant in the owner's
browser, at the owner's request; counts are from the API (`reports/openalex-api.json`).

| Topic | OpenAlex holds | OpenAlex retrieves | Included found, OpenAlex | Times as many | OpenAlex | Included found, AllSearch | AllSearch (share, breadth) |
|---|---|---|---|---|---|---|---|
""" + "\n".join(table) + """

"Holds" and "retrieves" are out of the sampled original records. OpenAlex's website lists
the differences in each translation; subject headings are searched there as words in title,
abstract and keywords.

"""
    return "\n\n".join(parts) + "\n\n" + section


def share_ok(row, sample):
    return openalex_run.share_passes(row["retrieved"], row["sampled"],
                                     sample[row["id"]]["original"])[0]


def main():
    text = DOC.read_text("utf-8")
    first = text.index("**")
    rest = text[text.index(MARK):]
    DOC.write_text(text[:first] + build() + rest, encoding="utf-8", newline="\n")
    print("rewrote", DOC.name)
    return 0


if __name__ == "__main__":
    sys.exit(main())
