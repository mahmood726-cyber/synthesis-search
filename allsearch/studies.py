"""Put PubMed records and registry trials together, one entry per trial.

A paper is linked to a trial only on a recorded identifier:
  * the registry entry lists the PubMed ID, as a results paper or as one it
    linked automatically (background references are not links); or
  * the PubMed record carries the trial number as a secondary source ID.
Nothing is matched on titles or text, so links that neither source records are
missed. "No linked paper found" does not mean unpublished.
"""
from . import eutils

EVIDENCE = {"RESULT": "registry names it as a results paper",
            "DERIVED": "registry links it automatically"}
CARRIED = "PubMed record carries the trial number"
BATCH = 100  # trial numbers per PubMed request
NAMED_LIMIT = 400  # papers in the search read for trial numbers the registry search missed
ID_LIMIT = 10_000


def link(pubmed, query, trials, named_limit=NAMED_LIMIT):
    """Group trials by whether the PubMed query retrieves a paper linked to them."""
    numbers = [t["nct"] for t in trials]
    links = {n: {} for n in numbers}
    for trial in trials:
        for pmid, kind in trial["references"]:
            if kind in EVIDENCE:
                links[trial["nct"]].setdefault(pmid, set()).add(EVIDENCE[kind])
    carrying = set()
    for start in range(0, len(numbers), BATCH):
        term = " OR ".join(f"{n}[si]" for n in numbers[start:start + BATCH])
        count, ids = pubmed.search(term, retmax=ID_LIMIT)
        if count != len(ids):
            raise eutils.PubMedError("too many papers carry these trial numbers to list")
        carrying.update(ids)
    papers = pubmed.describe(sorted(carrying, key=int))
    for pmid, paper in papers.items():
        for number in paper["ncts"]:
            if number in links:
                links[number].setdefault(pmid, set()).add(CARRIED)

    # The other direction: papers in the search naming trials the registry search missed.
    named_total, named_ids = pubmed.search(
        f"({query}) AND clinicaltrials.gov[si]", retmax=named_limit)
    named = pubmed.describe(named_ids)
    others = {}
    for pmid in named_ids:
        for number in named.get(pmid, {}).get("ncts", []):
            if number not in links:
                others.setdefault(number, []).append(pmid)
    papers.update(named)

    linked = sorted({p for found in links.values() for p in found}, key=int)
    inside = pubmed.matching(query, linked)
    papers.update(pubmed.describe([p for p in linked if p not in papers]))
    groups = {"retrieved": [], "not_retrieved": [], "no_paper": []}
    for trial in trials:
        found = [{"pmid": p, "evidence": sorted(e), "retrieved": p in inside}
                 for p, e in links[trial["nct"]].items()]
        found.sort(key=lambda f: (not f["retrieved"], -len(f["evidence"]), -int(f["pmid"])))
        results = [f for f in found if EVIDENCE["RESULT"] in f["evidence"]]
        missed = bool(results) and not any(f["retrieved"] for f in results)
        name = ("no_paper" if not found else
                "not_retrieved" if missed or not found[0]["retrieved"] else "retrieved")
        groups[name].append(dict(trial, papers=found))
    return {"groups": groups, "papers": papers, "other_trials": others,
            "named_total": named_total, "named_read": len(named_ids)}
