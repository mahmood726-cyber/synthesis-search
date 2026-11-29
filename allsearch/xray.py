"""Search X-ray: what a strategy catches, why it misses, and what each part costs."""
import datetime as dt

from . import __version__, eutils, headings, lint, ovid, pubmed, stats

LIST_LIMIT = 10_000  # most PMIDs one PubMed search will return


def factors(lines, final):
    """Split the final line into the conditions a record must satisfy.

    Returns [(line_number, node, wanted)]. wanted=False marks an exclusion.
    """
    table = {line.number: line for line in lines}
    found = {}

    def walk(node, number):
        if isinstance(node, ovid.Ref):
            target = table[node.line]
            if target.error:
                raise pubmed.Untranslatable(f"line {node.line}: {target.error}")
            walk(target.node, node.line)
        elif isinstance(node, ovid.Bool) and node.op == "and":
            for part in node.parts:
                walk(part, number)
        elif isinstance(node, ovid.Not):
            walk(node.keep, number)
            drop, at = node.drop, number
            if isinstance(drop, ovid.Ref):
                at, drop = drop.line, table[drop.line].node
            found[(at, drop, False)] = None
        elif isinstance(node, ovid.UnsupportedLimit):
            walk(node.child, number)
        else:
            found[(number, node, True)] = None

    walk(ovid.Ref(final), final)
    return list(found)


def date_limit(lines):
    """(start, end) that every record of the final line must fall in, or None."""
    ranges = [(node.start, node.end) for _, node, wanted in factors(lines, len(lines))
              if wanted and isinstance(node, ovid.Dates)]
    if not ranges:
        return None
    return max(start for start, _ in ranges), min(end for _, end in ranges)


def _without(raw_lines, number, index, mesh):
    """The final query with one OR operand of one line removed."""
    lines = ovid.parse(raw_lines)
    target = lines[number - 1]
    parts = target.node.parts[:index] + target.node.parts[index + 1:]
    target.node = parts[0] if len(parts) == 1 else ovid.Bool("or", parts)
    return pubmed.Compiler(lines, **mesh).query(line=len(lines))


def _label(raw_lines, node, number):
    if isinstance(node, ovid.Ref):
        return node.line, raw_lines[node.line - 1].strip()
    if isinstance(node, ovid.Term):
        return number, node.text
    if isinstance(node, ovid.Heading):
        return number, f"{'exp ' if node.explode else ''}{node.name}/"
    return number, "(grouped terms)"


def unrecognised(warnings, variants):
    """Terms PubMed says it could not find, leaving out spellings we generated."""
    out = {}
    for kind, value in warnings:
        if kind not in ("phrasesnotfound", "quotedphrasesnotfound"):
            continue
        if str(value).lower().endswith(("[pa]", "[pharmacological action]")):
            continue  # most headings are not drug actions; we add [pa] ourselves
        bare = str(value).split("[")[0].strip('" ').lower()
        if bare not in variants and len(bare) > 1:
            out[str(value)] = None
    return list(out)


def _pmids(values):
    out = list(dict.fromkeys(str(v).strip() for v in values if str(v).strip()))
    if any(not v.isdecimal() for v in out):
        raise ValueError("known studies must be given as PMIDs (digits only)")
    return out


SPARE = 10  # requests kept back from line counting


def _recall(found, total):
    interval = stats.exact_interval(found, total)
    return {"recall": found / total if total else None,
            "interval": list(interval) if interval else None}


def xray(raw_lines, seeds, client=None, detail=False, title="Search strategy",
         held_out=(), reveal=False, line_counts=False):
    """Run a strategy on PubMed against PMIDs known to be relevant.

    held_out studies are a test: only their counts are reported unless reveal is
    set, so that the search is not adjusted to fit them.
    """
    client = client or eutils.PubMed()
    seeds, held_out = _pmids(seeds), _pmids(held_out)
    if set(seeds) & set(held_out):
        raise ValueError("a study cannot be both a tuning study and a held-back study")
    lines = ovid.parse(raw_lines)
    final = len(lines)
    pubmed.Compiler(lines).query(line=final)  # fail before any request if untranslatable
    report = {
        "title": title, "source": "PubMed",
        "run_at": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        "strategy": list(raw_lines),
        "lint": lint.lint(raw_lines),
        "status": "complete", "incomplete_reason": "",
    }
    database = {"build": "", "last_update": ""}
    try:
        database = client.info()
    except eutils.BudgetExhausted:
        raise
    except eutils.PubMedError as error:
        report["database_note"] = str(error)
    compiler, query, report["records"], ids, mesh = headings.search(client, lines, LIST_LIMIT)
    report["query"], report["repaired_headings"] = query, mesh["headings"]
    report["notes"] = [vars(n) for n in compiler.notes]
    saved = ids if len(ids) == report["records"] else None
    report["receipt"] = {
        "tool_version": __version__, "database": database,
        "strategy_sha256": stats.digest(f"{n} {t}" for n, t in enumerate(raw_lines, 1)),
        "query_sha256": stats.digest([query]),
        "known_sha256": stats.digest(seeds),
        "held_out_sha256": stats.digest(held_out) if held_out else None,
        "result_ids": saved,
        "result_sha256": stats.digest(saved) if saved is not None else None,
        "line_counts": [],
    }
    known = client.matching(None, seeds)
    found = client.matching(query, sorted(known, key=int))
    missed = sorted(known - found, key=int)
    report["known"] = {
        "given": len(seeds), "in_pubmed": len(known),
        "not_in_pubmed": sorted(set(seeds) - known, key=int),
        "found": sorted(found, key=int),
        **_recall(len(found), len(known)),
    }
    report["held_out"] = None
    if held_out:
        present = client.matching(None, held_out)
        hit = client.matching(query, sorted(present, key=int))
        report["held_out"] = {
            "given": len(held_out), "in_pubmed": len(present), "found": len(hit),
            **_recall(len(hit), len(present)), "revealed": bool(reveal),
            "missed": sorted(present - hit, key=int) if reveal else None,
        }
    blocks = []
    for number, node, wanted in factors(lines, final):
        blocks.append({"line": number, "text": raw_lines[number - 1].strip(),
                       "wanted": wanted, "blocks": [], "operands": [], "_node": node})
    report["missed"] = []
    try:
        details = client.describe(missed)
        report["missed"] = [dict({"pmid": p, "blocked_by": []},
                                 **details.get(p, {"title": "", "year": "", "mesh": []}))
                            for p in missed]
        if missed:
            for block in blocks:
                part = compiler.compile(block["_node"], block["wanted"], block["line"])
                if part is pubmed.ALL or part is pubmed.NONE:
                    continue
                hit = client.matching(part, missed)
                block["blocks"] = sorted(set(missed) - hit if block["wanted"] else hit, key=int)
                for study in report["missed"]:
                    if study["pmid"] in block["blocks"]:
                        study["blocked_by"].append(block["line"])
        if detail:
            for block in blocks:
                node = block["_node"]
                if not (block["wanted"] and isinstance(node, ovid.Bool) and node.op == "or"
                        and lines[block["line"] - 1].node == node):
                    continue
                for index, operand in enumerate(node.parts):
                    number, text = _label(raw_lines, operand, block["line"])
                    narrower = _without(raw_lines, block["line"], index, mesh)
                    records = client.search(narrower)[0]
                    kept = client.matching(narrower, sorted(found, key=int))
                    block["operands"].append({
                        "line": number, "text": text,
                        "records_only": report["records"] - records,
                        "known_only": sorted(found - kept, key=int)})
        if line_counts:
            for line in lines:
                entry = {"line": line.number, "records": None, "note": ""}
                if client.budget - client.used <= SPARE:
                    # Keep enough requests to finish the rest of the page.
                    entry["note"] = "not counted: the request limit is nearly reached"
                else:
                    try:
                        entry["records"] = client.search(
                            pubmed.Compiler(lines, **mesh).query(line=line.number))[0]
                    except pubmed.Untranslatable as error:
                        entry["note"] = str(error)
                report["receipt"]["line_counts"].append(entry)
    except eutils.BudgetExhausted as error:
        report["status"], report["incomplete_reason"] = "partial", str(error)
    for block in blocks:
        del block["_node"]
    report["blocks"] = blocks
    report["unrecognised"] = unrecognised(client.warnings, compiler.variants)
    report["pubmed_warnings"] = [{"kind": k, "value": v} for k, v in client.warnings]
    report["requests"] = client.used
    return report
