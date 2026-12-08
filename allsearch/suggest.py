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


def written(name):
    """The Ovid line for a heading, or "" if the parser would not read it back."""
    for line in (f"exp {name}/", f'exp "{name}"/'):
        node = ovid.parse_line(line, 1).node
        if isinstance(node, ovid.Heading) and node.name == name:
            return line
    return ""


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
