"""Subject headings that missed studies carry and the strategy does not name.

Suggestions only: nothing is added to a search. They come from the known studies the
searcher listed (held-back studies are never used), so they cost no extra request.
"""
from . import ovid

LIMIT = 8  # headings shown for one line
# Carried by so many records that adding one would not describe any idea.
GENERIC = frozenset((
    "Humans", "Animals", "Male", "Female", "Adult", "Aged", "Aged, 80 and over", "Middle Aged",
    "Young Adult", "Adolescent", "Child", "Child, Preschool", "Infant", "Infant, Newborn",
    "Pregnancy", "Treatment Outcome", "Time Factors", "Follow-Up Studies", "Prospective Studies",
    "Retrospective Studies"))
TRIAL_TYPES = frozenset(("randomized controlled trial", "controlled clinical trial"))


def limits(strategy):
    """Line numbers that are a limit (dates, language, humans): no topic heading belongs there."""
    return {line.number for line in ovid.parse(strategy) if line.text.lower().startswith("limit ")}


def written(name):
    """The Ovid line for a heading, or "" if the parser would not read it back."""
    for line in (f"exp {name}/", f'exp "{name}"/'):
        node = ovid.parse_line(line, 1).node
        if isinstance(node, ovid.Heading) and node.name == name:
            return line
    return ""


def _terms(node, table, seen):
    """Every Term in a node, through references to other lines."""
    if isinstance(node, ovid.Term):
        yield node
    elif isinstance(node, ovid.Ref):
        if node.line not in seen:
            seen.add(node.line)
            yield from _terms(table[node.line].node, table, seen)
    elif isinstance(node, ovid.Not):
        yield from _terms(node.keep, table, seen)
    elif isinstance(node, ovid.UnsupportedLimit):
        yield from _terms(node.child, table, seen)
    elif isinstance(node, (ovid.Bool, ovid.Adj)):
        for part in node.parts:
            yield from _terms(part, table, seen)


def trial_filters(strategy):
    """Line numbers that filter by study design, under them a publication type naming trials
    or one of the two trial types written as words in any field.

    Nothing is suggested for these. A topic term added there lets any kind of study through.
    """
    table = {line.number: line for line in ovid.parse(strategy)}
    return {number for number, line in table.items()
            if any(("pt" in t.fields and "trial" in t.text.lower()) or t.text.lower() in TRIAL_TYPES
                   for t in _terms(line.node, table, set()))}


def headings(report):
    """[(line, studies it stops, [(Ovid line, studies carrying it)])] for a finished run."""
    named = {node.name.lower() for line in ovid.parse(report["strategy"])
             for node in ovid._walk(line.node) if isinstance(node, ovid.Heading)}
    named |= {new.lower() for new in report.get("repaired_headings", {}).values()}
    mesh = {study["pmid"]: study["mesh"] for study in report["missed"]}
    stopped = {}
    for block in report["blocks"]:
        if block["wanted"] and block["blocks"]:
            stopped.setdefault(block["line"], {}).update(dict.fromkeys(block["blocks"]))
    out = []
    for number, pmids in stopped.items():
        counts = {}
        for pmid in pmids:
            for name in dict.fromkeys(mesh.get(pmid, [])):
                if name not in GENERIC and name.lower() not in named:
                    counts[name] = counts.get(name, 0) + 1
        items = []
        for name, count in sorted(counts.items(), key=lambda item: (-item[1], item[0])):
            if line := written(name):
                items.append((line, count))
            if len(items) == LIMIT:
                break
        out.append((number, len(pmids), items))
    return out
