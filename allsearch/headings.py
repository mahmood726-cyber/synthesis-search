"""Subject headings PubMed does not recognise.

A strategy may name a heading by an entry term, which PubMed's [mh] does not
accept. Those headings are looked up in NCBI's MeSH database and searched under
the heading found. Only names PubMed itself reported are looked up.
"""
from . import ovid, pubmed

NOT_FOUND = ("phrasesnotfound", "quotedphrasesnotfound")
HEADING_TAGS = ("[mh]", "[mh:noexp]", "[majr]", "[majr:noexp]")


def _walk(node):
    if isinstance(node, ovid.Heading):
        yield node
    for child in getattr(node, "parts", ()):
        yield from _walk(child)
    for name in ("keep", "drop", "child"):
        child = getattr(node, name, None)
        if child is not None:
            yield from _walk(child)


def reported(lines, warnings):
    """Strategy headings that PubMed said it could not find."""
    missing = set()
    for kind, value in warnings:
        text = str(value)
        if kind in NOT_FOUND and text.lower().endswith(HEADING_TAGS):
            missing.add(text.rsplit("[", 1)[0].strip('" ').split("/")[0].lower())
    found = {}
    for line in lines:
        for node in _walk(line.node):
            name = pubmed.clean(node.name)
            if name.lower() in missing:
                found.setdefault(name.lower(), name)
    return list(found.values())


def search(client, lines, retmax=0):
    """Run the final line, repairing unrecognised headings if possible.

    Returns (compiler, query, count, ids, repairs).
    """
    compiler = pubmed.Compiler(lines)
    query = compiler.query(line=len(lines))
    count, ids = client.search(query, retmax=retmax)
    repairs = {}
    for name in reported(lines, client.warnings):
        heading = client.mesh_heading(name)
        if heading and heading.lower() != name.lower():
            repairs[name.lower()] = heading
    if repairs:
        repaired = pubmed.Compiler(lines, headings=repairs)
        text = repaired.query(line=len(lines))
        if text != query:  # an excluded heading is left as written
            compiler, query = repaired, text
            count, ids = client.search(query, retmax=retmax)
    return compiler, query, count, ids, repairs
