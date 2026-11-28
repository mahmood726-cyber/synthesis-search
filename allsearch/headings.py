"""What the translator needs to ask NCBI's MeSH database about headings.

A strategy may name a heading by an entry term, which PubMed's [mh] does not
accept. Names PubMed itself reports are looked up and searched under the heading
found. PubMed's [pa] does not include narrower drug classes, so those under each
exploded heading are looked up too.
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


def exploded(lines):
    """Headings the translator also searches as a pharmacological action."""
    return sorted({pubmed.clean(node.name) for line in lines for node in _walk(line.node)
                   if node.explode and not node.major and not node.subheadings})


def search(client, lines, retmax=0):
    """Run the final line, with what MeSH can add to the translation.

    Returns (compiler, query, count, ids, mesh), where mesh holds the Compiler
    arguments used: {"headings": ..., "classes": ...}.
    """
    final = len(lines)
    compiler = pubmed.Compiler(lines)
    query = compiler.query(line=final)
    # Headings PubMed does not recognise are only known after a search.
    count, ids = client.search(query, retmax=retmax)
    mesh = {"headings": {}, "classes": {}}
    for name in reported(lines, client.warnings):
        heading = client.mesh_heading(name)
        if heading and heading.lower() != name.lower():
            mesh["headings"][name.lower()] = heading
    searched = [mesh["headings"].get(n.lower(), n) for n in exploded(lines)]
    mesh["classes"] = client.narrower_drug_classes(searched)
    if mesh["headings"] or mesh["classes"]:
        improved = pubmed.Compiler(lines, **mesh)
        text = improved.query(line=final)
        if text != query:  # an excluded heading is left as written
            compiler, query = improved, text
            count, ids = client.search(query, retmax=retmax)
    return compiler, query, count, ids, mesh
