"""How much of an original search result does the translated query still retrieve?

Recall of included studies can look complete while a translation loses much of the
original result, so this measures the whole result set.
"""
from . import eutils, ovid, pubmed, stats, xray

CHUNK = 500  # PMIDs checked per request
SAMPLE = 20  # lost records traced back to a strategy line


def _cutoff(client, available):
    """Entry date of the highest PMID that has one; books, for example, may not."""
    for pmid in sorted(available, key=int, reverse=True)[:3]:
        try:
            return client.entry_date(pmid)
        except eutils.BudgetExhausted:
            raise
        except eutils.PubMedError:
            continue
    return None


def measure(raw_lines, original, client, included=(), sample=SAMPLE):
    """Compare a translation with the PMIDs the original search retrieved.

    Records no longer in PubMed are counted separately: no translation could find
    them. The cutoff is the entry date of the highest original PMID still there, an
    estimate of the original search date that is, if anything, early.
    """
    original = set(map(str, original))
    included = set(map(str, included))
    if not original:
        raise ValueError("the original result set is empty: nothing to compare")
    if not included <= original:
        raise ValueError("included studies must lie inside the original result set")
    lines = ovid.parse(raw_lines)
    compiler = pubmed.Compiler(lines)
    final = len(lines)
    query = compiler.query(line=final)
    records, ids = client.search(query, retmax=xray.LIST_LIMIT)
    if len(ids) == records:
        found = original & set(ids)
    else:
        found = client.matching(query, sorted(original, key=int), size=CHUNK)
    lost = client.matching(None, sorted(original - found, key=int), size=CHUNK)
    available = found | lost
    cutoff = until = None
    if available:
        cutoff = _cutoff(client, available)
    if cutoff:
        until = client.search(f'({query}) AND ("1800/01/01"[edat] : "{cutoff}"[edat])')[0]
    picked = stats.spread(lost, sample)
    blocked_by, unexplained = [], set(picked)
    if picked:
        for number, node, wanted in xray.factors(lines, final):
            part = compiler.compile(node, wanted, number)
            if part is pubmed.ALL or part is pubmed.NONE:
                continue
            hit = client.matching(part, picked)
            blocked = set(picked) - hit if wanted else hit
            if blocked:
                unexplained -= blocked
                blocked_by.append({"line": number, "text": raw_lines[number - 1].strip(),
                                   "wanted": wanted, "pmids": sorted(blocked, key=int)})
    return {
        "query_sha256": stats.digest([query]),
        "records": records,
        "cutoff": cutoff,
        "records_to_cutoff": until,
        "original": len(original),
        "no_longer_in_pubmed": len(original) - len(available),
        "retrieved": len(found),
        "share": len(found) / len(available) if available else None,
        "widening": None if until is None else until / len(available),
        "lost": sorted(lost, key=int),
        "sampled": picked,
        "blocked_by": blocked_by,
        "unexplained": sorted(unexplained, key=int),
        "included": len(included & available),
        "included_found": len(included & found),
        "notes": len(compiler.notes),
    }
