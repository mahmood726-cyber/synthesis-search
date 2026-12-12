"""Words on missed studies that the strategy does not search.

Suggestions only: nothing is added to a search. They come from the known studies the
searcher listed (held-back studies are never used), from records already fetched.
"""
import re

from . import ovid

LIMIT = 8  # words of each kind shown for one line
STEM = 5  # letters two forms of a word must share
TEXT_FIELDS = frozenset(("ti", "ab", "tw", "mp", "kw", "kf"))
WORD = re.compile(r"[a-z][a-z0-9]*")
# Carried by so many records that adding one would not describe any idea.
COMMON = frozenset("""
about after among analysis also because been before being between both case cases cohort compare compared
comparing comparison conclusion conclusions control controlled controls could data days design double during
each effect effective effectiveness effects efficacy either evaluate evaluated evaluation evidence first
follow followed following from group groups have however into meta method methods month months more most
multicenter multicentre objective observational only other outcome outcomes over patient patients placebo
primary prospective random randomised randomized randomly receive received receiving report reported
research response result results retrospective review safety significant significantly study studies
subjects systematic than that their there these this those three through treated treatment treatments
trial trials under using versus weeks were when where which while with within without year years blind
""".split())


def terms(node, table=None, seen=None):
    """Every Term in a node; through references too when a table of lines is given."""
    seen = set() if seen is None else seen
    if isinstance(node, ovid.Term):
        yield node
    elif isinstance(node, ovid.Ref):
        if table is not None and node.line not in seen:
            seen.add(node.line)
            yield from terms(table[node.line].node, table, seen)
    elif isinstance(node, ovid.Not):
        yield from terms(node.keep, table, seen)
    elif isinstance(node, ovid.UnsupportedLimit):
        yield from terms(node.child, table, seen)
    elif isinstance(node, (ovid.Bool, ovid.Adj)):
        for part in node.parts:
            yield from terms(part, table, seen)


def trial_filters(strategy):
    """Line numbers that filter by study design: a publication type naming trials, under them.

    Nothing is suggested for these. A topic term added there lets any kind of study through.
    """
    table = {line.number: line for line in ovid.parse(strategy)}
    return {number for number, line in table.items()
            if any("pt" in t.fields and "trial" in t.text.lower() for t in terms(line.node, table))}


def written_words(term):
    """The words of a term as written, lower case, with their truncation marks."""
    return re.findall(r"[a-z0-9*$?#]+", term.text.lower())


def pattern(word):
    """What a written word matches: * and $ any ending, ? at most one letter, # one letter."""
    out = ""
    for char in word:
        out += "[a-z0-9]*" if char in "*$" else "[a-z0-9]?" if char == "?" else \
            "[a-z0-9]" if char == "#" else char
    return re.compile(out + r"[0-9]*" if word[-1:] in "*$" else out)


def stem(word):
    """The letters before the first truncation or wildcard mark."""
    return re.split(r"[*$?#]", word)[0]


def _other_form(word, stems):
    for base in stems:
        need = max(STEM, len(base) - 3)
        if len(base) >= STEM and len(word) >= need and word[:need] == base[:need]:
            return True
    return False


def _tokens(study, parts):
    text = " ".join(study.get(part) or "" for part in parts)
    return set(WORD.findall(text.lower()))


def words(report):
    """[(line, studies it stops, [(word, studies)] other forms, [(word, studies)] other words)]."""
    lines = ovid.parse(report["strategy"])
    table = {line.number: line for line in lines}
    searched = {w for line in lines for t in terms(line.node) for w in written_words(t)}
    patterns = [pattern(w) for w in sorted(searched)]
    studies = {study["pmid"]: study for study in report["missed"]}
    stopped = {}
    for block in report["blocks"]:
        if block["wanted"] and block["blocks"]:
            stopped.setdefault(block["line"], {}).update(dict.fromkeys(block["blocks"]))
    out = []
    for number, pmids in stopped.items():
        stems = {stem(w) for t in terms(table[number].node, table) for w in written_words(t)}
        forms, others = {}, {}
        for pmid in pmids:
            study = studies.get(pmid, {})
            named = _tokens(study, ("title", "keywords"))
            for word in _tokens(study, ("title", "keywords", "abstract")):
                if len(word) < 4 or any(p.fullmatch(word) for p in patterns):
                    continue
                if _other_form(word, stems):
                    forms[word] = forms.get(word, 0) + 1
                elif word in named and word not in COMMON:
                    others[word] = others.get(word, 0) + 1
        ranked = [sorted(found.items(), key=lambda item: (-item[1], item[0]))[:LIMIT]
                  for found in (forms, others)]
        out.append((number, len(pmids), ranked[0], ranked[1]))
    return out
