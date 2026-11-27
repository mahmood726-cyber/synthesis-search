"""Compare two saved X-ray runs."""


def diff(old, new):
    for name, report in (("first", old), ("second", new)):
        if "receipt" not in report:
            raise ValueError(f"the {name} report has no receipt; run it again")
    a, b = old["receipt"], new["receipt"]
    lines = [
        f"runs: {old['run_at']}  ->  {new['run_at']}",
        f"PubMed build: {a['database']['build'] or 'not recorded'}  ->  "
        f"{b['database']['build'] or 'not recorded'}",
        f"strategy changed: {'yes' if a['strategy_sha256'] != b['strategy_sha256'] else 'no'}",
        f"translated query changed: {'yes' if a['query_sha256'] != b['query_sha256'] else 'no'}",
        f"records: {old['records']:,}  ->  {new['records']:,}",
    ]
    if a["result_ids"] is None or b["result_ids"] is None:
        lines.append("records added or removed: not known (a result list was not saved)")
    else:
        before, after = set(a["result_ids"]), set(b["result_ids"])
        lines.append(f"records added: {len(after - before):,}; removed: {len(before - after):,}")
    same = a["known_sha256"] == b["known_sha256"]
    if not same:
        lines.append("the two runs used different known studies, so recall is not comparable")
    else:
        before, after = set(old["known"]["found"]), set(new["known"]["found"])
        lines.append(f"known studies gained: {sorted(after - before, key=int)}; "
                     f"lost: {sorted(before - after, key=int)}")
    x, y = old.get("held_out"), new.get("held_out")
    if x and y and a["held_out_sha256"] == b["held_out_sha256"]:
        lines.append(f"held-back studies found: {x['found']} of {x['in_pubmed']}  ->  "
                     f"{y['found']} of {y['in_pubmed']}")
    return "\n".join(lines)
