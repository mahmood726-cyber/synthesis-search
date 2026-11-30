"""Copying a strategy damages it. The result must be the same search, a refusal or a warning."""
import json
import re
from pathlib import Path

import pytest

from allsearch import inputs, lint, ovid, pubmed, web

ROOT = Path(__file__).resolve().parents[1]
MP = " [mp=title, abstract, original title, name of substance word, subject heading word]"


def numbered(lines):
    return [f"{n}. {line}" for n, line in enumerate(lines, 1)]


def each(change):
    return lambda lines: [change(line) for line in lines]


# Damage that must leave the search exactly as it was.
HARMLESS = {
    "non-breaking spaces": each(lambda s: s.replace(" ", "\u00a0")),
    "double spaces": each(lambda s: s.replace(" ", "  ")),
    "curly quotes": each(lambda s: re.sub(r'"([^"]*)"', "\u201c\\1\u201d", s)),
    "en dash ranges": each(lambda s: re.sub(r"(?<=\d)-(?=\d)", "\u2013", s)),
    "lower case": each(str.lower),
    "semicolons": each(lambda s: s + ";"),
    "bullets": each(lambda s: "\u2022 " + s),
    "dash bullets": each(lambda s: "- " + s),
    "zero width space": each(lambda s: re.sub(r"(\w{3})(\w{3})", "\\1\u200b\\2", s, count=1)),
    "soft hyphen": each(lambda s: re.sub(r"(\w{3})(\w{3})", "\\1\u00ad\\2", s, count=1)),
    "mp explanation": each(lambda s: re.sub(r"(\.mp\.?)", "\\1" + MP, s)),
    "numbered": numbered,
    "counts in brackets": each(lambda s: s + " (1,234)"),
    "numbered with counts": lambda ls: numbered([s + " (1234)" for s in ls]),
}
# Damage that may be refused or flagged, but never searched differently without saying.
HARMFUL = {
    "counts after tabs": each(lambda s: s + "\t1234"),
    "counts after spaces": each(lambda s: s + " 1234"),
    "a count on some lines only": lambda ls: [s + " (12)" if n % 2 else s
                                              for n, s in enumerate(ls)],
    "tabs for spaces": each(lambda s: s.replace(" ", "\t")),
    "upper case": each(str.upper),
    "full stops": each(lambda s: s if s.endswith(".") else s + "."),
    "commas": each(lambda s: s + ","),
    "page number line": lambda ls: ls[: len(ls) // 2] + ["12"] + ls[len(ls) // 2:],
    "page footer": lambda ls: ls + ["Page 3 of 7"],
    "title line": lambda ls: ["Ovid MEDLINE ALL"] + ls,
}


def search(lines):
    try:
        read = inputs.strategy_lines("\n".join(lines))
        return pubmed.translate(read)[0], bool(lint.unused(lint.lint(read)))
    except ValueError:
        return None, False


def same_terms(one, other):
    """"MRI or MRi" becomes one term when the case is changed; PubMed ignores case."""
    def terms(query):
        return set(re.sub(r"[()]", " ", query.lower()).split())
    return terms(one) == terms(other)


def strategies():
    for path in sorted((ROOT / "data" / "benchmark").glob("clef2019-*.json")):
        for topic in json.loads(path.read_text(encoding="utf-8"))["topics"]:
            query, flagged = search(topic["query_lines"])
            if query is not None:
                yield topic["id"], topic["query_lines"], query, flagged


BASE = list(strategies())


def test_there_are_enough_strategies_to_damage():
    assert len(BASE) >= 55


@pytest.mark.parametrize("name", sorted(HARMLESS))
def test_harmless_damage_changes_nothing(name):
    changed = []
    for ident, lines, query, _ in BASE:
        new = search(HARMLESS[name](lines))[0] or ""
        if new.lower() != query.lower() and not (name == "lower case" and same_terms(new, query)):
            changed.append(ident)
    assert not changed


@pytest.mark.parametrize("name", sorted(HARMFUL))
def test_other_damage_is_never_silent(name):
    silent = []
    for ident, lines, query, flagged in BASE:
        damaged = HARMFUL[name](lines)
        new, warned = search(damaged)
        if damaged == lines or new is None or new.lower() == query.lower():
            continue
        if name == "upper case" and same_terms(new, query):
            continue
        if not (warned and not flagged):
            silent.append(ident)
    assert not silent


@pytest.mark.parametrize("line", [
    "((asthma or wheeze.ti.", "asthma or wheeze).ti.", "12", "Page 3 of 7", "Ovid MEDLINE ALL"])
def test_a_sign_of_damage_anywhere_stops_the_search(line):
    with pytest.raises(pubmed.Untranslatable, match="line 2 cannot be read"):
        pubmed.translate(["child.ti.", line, "asthma.ti.", "1 and 3"])


def test_a_bracket_inside_quotation_marks_is_not_damage():
    assert "partner" not in ovid.parse(['"phase 1)".ti.'])[0].error


def test_a_strategy_must_end_by_joining_lines():
    with pytest.raises(pubmed.Untranslatable, match="does not join"):
        pubmed.translate(["asthma.ti.", "child.ti."])
    assert pubmed.translate(["asthma.ti."])[0] == "asthma[ti]"


def test_upper_case_subheadings_are_read():
    assert pubmed.translate(["Asthma/DT, TH"]) == pubmed.translate(["Asthma/dt, th"])


def test_a_full_stop_after_a_line_number_is_not_a_word():
    assert pubmed.translate(["asthma.ti.", "child.ti.", "1 and 2."])[0] == \
        "(asthma[ti] AND child[ti])"


def test_ovids_field_explanation_is_ignored_and_noted():
    line = "asthma.mp. [mp=title, abstract, original title]"
    assert pubmed.translate([line])[0] == "asthma[all]"
    assert any("explanation" in note for note in ovid.parse([line])[0].notes)


def test_bare_result_counts_are_refused_with_the_reason():
    with pytest.raises(ValueError, match="result counts"):
        inputs.strategy_lines("asthma.ti. 1234\nchild.ti. 99\n1 and 2 7")


def test_counts_in_brackets_on_every_line_are_removed_and_counted():
    text = "1 asthma.ti. (1,234)\n2 child.ti. (99)\n3 1 and 2 (7)"
    assert inputs.strategy_lines(text) == ["asthma.ti.", "child.ti.", "1 and 2"]
    assert inputs.counts_removed(text) == 3
    assert inputs.counts_removed("asthma.ti.\nchild.ti. (99)\n1 and 2") == 0
    assert "removed from the end of all 3 lines" in web.counts_note(inputs.counts_removed(text))
