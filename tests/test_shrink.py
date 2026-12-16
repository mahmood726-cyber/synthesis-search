"""A query over PubMed's wildcard limit is rewritten without changing its meaning."""
import random
import re

from allsearch import pubmed, shrink


def holds(tree, truth):
    if isinstance(tree, str):
        return truth(tree)
    op, parts = tree
    values = [holds(p, truth) for p in parts]
    if op == "NOT":
        return values[0] and not any(values[1:])
    return all(values) if op == "AND" else any(values)


def assert_same_meaning(query, rewritten, cases=2000):
    """Truth is decided by a set of words: "stem*" holds if any of them starts with stem."""
    before, after = shrink.parse(query), shrink.parse(rewritten)
    words = sorted({w.lower() for w in re.findall(r"[A-Za-z0-9]+", query)})
    rng = random.Random(7)
    for _ in range(cases):
        share = rng.choice((0.02, 0.1, 0.3, 0.7))
        present = {w for w in words if rng.random() < share}

        def truth(term):
            found = re.fullmatch(r"([A-Za-z0-9]+)(\*?)\[([a-z]+)\]", term)
            if not found:
                return sum(map(ord, term)) % 7 < 7 * share
            stem = found[1].lower()
            return any(w.startswith(stem) for w in present) if found[2] else stem in present

        assert holds(before, truth) == holds(after, truth)


def test_shared_part_is_written_once():
    query = "((heart[tiab] AND (defec*[tiab] OR anomal*[tiab])) OR (neural[tiab] AND (defec*[tiab] OR anomal*[tiab])))"
    result = shrink.shorter(query)
    assert result == "((heart[tiab] OR neural[tiab]) AND (defec*[tiab] OR anomal*[tiab]))"
    assert_same_meaning(query, result)


def test_covered_terms_only_in_the_same_field():
    query = "(disab*[tiab] OR disability*[tiab] OR disab[tiab] OR disabled[ti] OR disab*[mh])"
    result = shrink.shorter(query)
    assert result == "(disab*[tiab] OR disabled[ti] OR disab*[mh])"


def test_exclusions_dates_and_proximity_survive():
    query = ('((("2000"[dp] : "2010"[dp]) AND (a1aa*[ti] OR a1aa*[ti] OR "heart attack"[tiab:~2])) '
             "NOT (Animals[mh] NOT Humans[mh]))")
    result = shrink.shorter(query)
    assert result.count("*") == 1
    assert '("2000"[dp] : "2010"[dp])' in result and '"heart attack"[tiab:~2]' in result
    assert_same_meaning(query, result)


def test_random_trees_keep_their_meaning():
    rng = random.Random(11)
    terms = [f"{s}{star}[{tag}]" for s in ("abcd", "abcde", "wxyz", "mnop")
             for star in ("*", "") for tag in ("ti", "tiab")]

    def tree(depth):
        if depth == 0 or rng.random() < 0.3:
            return rng.choice(terms)
        return (rng.choice(("AND", "OR", "OR", "NOT")), tuple(tree(depth - 1) for _ in range(rng.randint(2, 4))))

    for _ in range(200):
        query = shrink.render(tree(3))
        assert_same_meaning(query, shrink.render(shrink.simplify(shrink.parse(query))), cases=60)


def test_unreadable_text_is_left_alone():
    for query in ("((a*[ti] OR b*[ti])", "(a*[ti] OR b*[ti] AND c*[ti])"):
        assert shrink.shorter(query) == query


def test_translation_uses_it_only_over_the_limit():
    words = " or ".join(f"word{n}aa*" for n in range(150))
    lines = [f"(alpha adj5 ({words})).ti,ab.", f"(beta adj5 ({words})).ti,ab.", "1 or 2"]
    query, _ = pubmed.translate(lines)
    assert query.count("*") == 150 <= pubmed.MAX_TRUNCATED
    one, _ = pubmed.translate(lines[:1])
    assert one.startswith("(alpha[tiab] AND (word0aa*[tiab]")
