"""Search X-ray: what a strategy catches, why it misses, and what each part costs."""
import datetime as dt

from . import eutils, lint, ovid, pubmed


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


def _without(raw_lines, number, index):
    """The final query with one OR operand of one line removed."""
    lines = ovid.parse(raw_lines)
    target = lines[number - 1]
    parts = target.node.parts[:index] + target.node.parts[index + 1:]
    target.node = parts[0] if len(parts) == 1 else ovid.Bool("or", parts)
    return pubmed.Compiler(lines).query(line=len(lines))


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


def xray(raw_lines, seeds, client=None, detail=False, title="Search strategy"):
    """Run a strategy on PubMed against PMIDs known to be relevant."""
    client = client or eutils.PubMed()
    seeds = list(dict.fromkeys(str(s).strip() for s in seeds if str(s).strip()))
    if any(not s.isdecimal() for s in seeds):
        raise ValueError("known studies must be given as PMIDs (digits only)")
    lines = ovid.parse(raw_lines)
    compiler = pubmed.Compiler(lines)
    final = len(lines)
    query = compiler.query(line=final)
    report = {
        "title": title, "source": "PubMed",
        "run_at": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        "strategy": list(raw_lines), "query": query,
        "notes": [vars(n) for n in compiler.notes],
        "lint": lint.lint(raw_lines),
        "status": "complete", "incomplete_reason": "",
    }
    report["records"] = client.search(query)[0]
    known = client.matching(None, seeds)
    found = client.matching(query, sorted(known, key=int))
    missed = sorted(known - found, key=int)
    report["known"] = {
        "given": len(seeds), "in_pubmed": len(known),
        "not_in_pubmed": sorted(set(seeds) - known, key=int),
        "found": sorted(found, key=int),
        "recall": len(found) / len(known) if known else None,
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
                    narrower = _without(raw_lines, block["line"], index)
                    records = client.search(narrower)[0]
                    kept = client.matching(narrower, sorted(found, key=int))
                    block["operands"].append({
                        "line": number, "text": text,
                        "records_only": report["records"] - records,
                        "known_only": sorted(found - kept, key=int)})
    except eutils.BudgetExhausted as error:
        report["status"], report["incomplete_reason"] = "partial", str(error)
    for block in blocks:
        del block["_node"]
    report["blocks"] = blocks
    report["unrecognised"] = unrecognised(client.warnings, compiler.variants)
    report["pubmed_warnings"] = [{"kind": k, "value": v} for k, v in client.warnings]
    report["requests"] = client.used
    return report
