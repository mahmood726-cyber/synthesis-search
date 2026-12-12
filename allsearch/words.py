"""Words on missed studies that the strategy does not search.

Only other forms of words already in the line that stops a study (ankle, ankles; infarct,
infarction). Suggestions only: nothing is added to a search. They come from the known studies the
searcher listed (held-back studies are never used), from records already fetched.
"""
import re

from . import ovid

LIMIT = 8  # words of each kind shown for one line
# A word and another form of it leave the same root once one of these is taken off each.
ENDINGS = ("ations ation ities ity ions ion ives ive ally ical als al ics ic ies ing ers er ed es is ia ae "
           "y s e a").split()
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


def roots(word):
    """What is left of a word after each ending it has; the word itself counts."""
    return {word} | {word[:-len(e)] for e in ENDINGS
                     if word.endswith(e) and len(word) - len(e) >= (3 if e in ("s", "es") else 4)}


def _tokens(study, parts):
    text = " ".join(study.get(part) or "" for part in parts)
    return set(WORD.findall(text.lower()))


def words(report):
    """[(line, studies it stops, [(word, studies, the word of the line it is a form of)])]."""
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
        here = {}  # root: the first word of the line, in order, that leaves it
        for base in sorted({stem(w) for t in terms(table[number].node, table) for w in written_words(t)}):
            for root in roots(base) if len(base) >= 3 else ():
                here.setdefault(root, base)
        found = {}
        for pmid in pmids:
            for word in _tokens(studies.get(pmid, {}), ("title", "keywords", "abstract")):
                if len(word) < 3 or word in COMMON or any(p.fullmatch(word) for p in patterns):
                    continue
                shared = sorted(roots(word) & here.keys(), key=lambda r: (-len(r), r))
                if shared:
                    count = found.get(word, (0, ""))[0]
                    found[word] = (count + 1, here[shared[0]])
        ranked = sorted(found.items(), key=lambda item: (-item[1][0], item[0]))[:LIMIT]
        out.append((number, len(pmids), [(word, count, base) for word, (count, base) in ranked]))
    return out
