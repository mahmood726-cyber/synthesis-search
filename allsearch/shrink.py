"""Write a generated PubMed query with fewer truncated words, without changing what it means.

PubMed refuses more than 256 wildcards. Used only on a query that is over that limit
(docs/wildcard-limit-protocol.md). Mirrored in js/shrink.js.

A tree is a string (one term) or (operator, parts).
"""
import re

TOKEN = re.compile(r'\(|\)|\s+(?:AND|OR|NOT)\s+|(?:"[^"]*"|\[[^\]]*\]|[^()"\[])+?'
                   r'(?=\s+(?:AND|OR|NOT)\s+|[()]|$)')
# Only in these fields is "stem*" known to include every longer word with the same start.
TRUNCATED = re.compile(r"([A-Za-z0-9]+)\*\[(ti|tiab|ot)\]")
TERM = re.compile(r"([A-Za-z0-9]+)\*?\[(ti|tiab|ot)\]")


def parse(text):
    tokens = [t.strip() for t in TOKEN.findall(text)]
    if "".join(tokens).replace(" ", "") != text.replace(" ", ""):
        raise ValueError("query not read in full")
    position = 0

    def node():
        nonlocal position
        token = tokens[position]
        position += 1
        if token != "(":
            return token
        parts, ops = [node()], []
        while tokens[position] != ")":
            ops.append(tokens[position])
            position += 1
            parts.append(node())
        position += 1
        if len(set(ops)) > 1:
            raise ValueError("mixed operators in one bracket")
        if ops:
            return (ops[0], tuple(parts))
        if not isinstance(parts[0], str):
            raise ValueError("doubled brackets")
        return f"({parts[0]})"  # a bracketed range of dates: one term

    tree = node()
    if position != len(tokens):
        raise ValueError("text after the query")
    return tree


def render(tree):
    if isinstance(tree, str):
        return tree
    return "(" + f" {tree[0]} ".join(map(render, tree[1])) + ")"


def stars(tree):
    if isinstance(tree, str):
        return tree.count("*")
    return sum(map(stars, tree[1]))


def _without_covered(parts):
    """Leave out of an OR each term that a shorter truncated term already finds."""
    stems = [m for m in (TRUNCATED.fullmatch(p) for p in parts if isinstance(p, str)) if m]

    def covered(part):
        term = TERM.fullmatch(part) if isinstance(part, str) else None
        return bool(term) and any(
            s[0] != part and s[2] == term[2] and term[1].lower().startswith(s[1].lower())
            and (len(s[1]) < len(term[1])) for s in stems)

    # "stem*" also finds the plain word "stem".
    exact = {(s[1].lower(), s[2]) for s in stems}

    def plain_twin(part):
        term = TERM.fullmatch(part) if isinstance(part, str) else None
        return bool(term) and "*" not in part and (term[1].lower(), term[2]) in exact

    return [p for p in parts if not covered(p) and not plain_twin(p)]


def _factor(parts):
    """(a AND x) OR (b AND x) is (a OR b) AND x: x is then written once."""
    while True:
        seen = {}
        for part in parts:
            if not isinstance(part, str) and part[0] == "AND":
                for child in part[1]:
                    seen[child] = seen.get(child, 0) + 1
        best, saving = None, 0
        for child, count in seen.items():
            if (count - 1) * stars(child) > saving:
                best, saving = child, (count - 1) * stars(child)
        if best is None:
            return parts
        rest, kept, at = [], [], None
        for part in parts:
            if not isinstance(part, str) and part[0] == "AND" and best in part[1]:
                at = len(kept) if at is None else at
                others = tuple(c for c in part[1] if c != best)
                rest.append(others[0] if len(others) == 1 else ("AND", others))
            else:
                kept.append(part)
        kept.insert(at, ("AND", (simplify(("OR", tuple(rest))), best)))
        parts = kept


def simplify(tree):
    if isinstance(tree, str):
        return tree
    op, parts = tree
    parts = [simplify(p) for p in parts]
    if op == "NOT":  # order matters: nothing is moved
        return (op, tuple(parts))
    flat = []
    for part in parts:
        flat.extend(part[1] if not isinstance(part, str) and part[0] == op else [part])
    parts = list(dict.fromkeys(flat))
    if op == "OR":
        parts = _factor(_without_covered(parts))
    return parts[0] if len(parts) == 1 else (op, tuple(parts))


def shorter(query):
    """The same query with fewer wildcards, or the query itself if it cannot be read."""
    try:
        result = render(simplify(parse(query)))
    except (ValueError, IndexError, RecursionError):
        return query
    return result if result.count("*") < query.count("*") else query
