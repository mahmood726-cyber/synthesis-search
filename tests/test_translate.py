import json
import re
from pathlib import Path

import pytest

from allsearch import lint, ovid, pubmed

ROOT = Path(__file__).resolve().parents[1]
TOPICS = {t["id"]: t for t in json.loads(
    (ROOT / "data" / "benchmark" / "clef2019-intervention-dev.json")
    .read_text(encoding="utf-8"))["topics"]}


def one(text, *earlier):
    return pubmed.translate([*earlier, text])


def q(text, *earlier):
    return one(text, *earlier)[0]


# ---- parsing ----------------------------------------------------------

@pytest.mark.parametrize("text,expected", [
    ("exp Pneumonectomy/", '("Pneumonectomy"[mh] OR "Pneumonectomy"[pa])'),
    ("Iodine/ ", '"Iodine"[mh:noexp]'),
    ("*Mental Disorders/", '"Mental Disorders"[majr:noexp]'),
    ("exp Thrombosis/pc", '"Thrombosis/prevention and control"[mh]'),
    ("Saphenous Vein/su [Surgery]", '"Saphenous Vein/surgery"[mh:noexp]'),
    ("randomized controlled trial.pt.", '"randomized controlled trial"[pt:noexp]'),
    ("randomized controlled trial.pt", '"randomized controlled trial"[pt:noexp]'),
    ("drug therapy.fs.", '"drug therapy"[sh]'),
    ("dt.fs.", '"drug therapy"[sh]'),
    ("humans.sh.", '"humans"[mh:noexp]'),
    ("placebo.ti.", "placebo[ti]"),
    ("placebo.ab,.", "placebo[tiab]"),
    ("maculopath$.tw.", "maculopath*[tiab]"),
    ("COPD.mp.", "COPD[all]"),
    ("AMINE F.mp.", "(AMINE[all] AND F[all])"),
    ("NIVS.ti,ab,kf", "(NIVS[tiab] OR NIVS[ot])"),
])
def test_single_lines(text, expected):
    assert q(text) == expected


def test_heading_or_chain():
    assert q("exp A/ or B/ or Cdef.ti.") == (
        '(("A"[mh] OR "A"[pa]) OR "B"[mh:noexp] OR Cdef[ti])')


def test_group_suffix_applies_to_every_term():
    assert q("(alpha or beta).ti.") == "(alpha[ti] OR beta[ti])"


def test_line_references_and_ranges():
    lines = ["aaaa.ti.", "bbbb.ti.", "cccc.ti."]
    assert q("or/1-3", *lines) == "(aaaa[ti] OR bbbb[ti] OR cccc[ti])"
    assert q("OR 1-3", *lines) == "(aaaa[ti] OR bbbb[ti] OR cccc[ti])"
    assert q("#1 AND #2", *lines) == "(aaaa[ti] AND bbbb[ti])"
    assert q("(1 or 2) not 3", *lines) == "((aaaa[ti] OR bbbb[ti]) NOT cccc[ti])"


def test_date_limits():
    assert q("limit 1 to ED=19460101-20180131", "aaaa.ti.") == (
        '(aaaa[ti] AND (("1946/01/01"[edat] : "2018/01/31"[edat]) OR '
        '("1946/01/01"[dcom] : "2018/01/31"[dcom])))')
    assert '[dp]' in q('limit 1 to yr="1966 - 1992"', "aaaa.ti.")


def test_unknown_limit_widens_and_says_so():
    query, notes = one("limit 1 to abstracts", "aaaa.ti.")
    assert query == "aaaa[ti]"
    assert any(n.effect == "may add records" and "abstracts" in n.text for n in notes)


@pytest.mark.parametrize("text,earlier", [
    ("CONTRACEPTION/ EXP", []),
    ("or/11-77", ["aaaa.ti."]),
    ("1 and 5", ["aaaa.ti."]),
    ("2 and 1", ["aaaa.ti."]),              # refers to itself
    ("aaaa or bbbb and cccc", []),          # ambiguous order
    ("(aaaa or bbbb", []),
    ("exp Neoplasms", []),
    ("Wounds and Injuries/", []),           # heading split by 'and'
    ("aaaa.ti. bbbb.ti.", []),
    ("Veins/zz", []),
    ("a*YAG.tw.", []),                      # one letter before an inner wildcard
    ("ab*.tw.", []),                        # stem too short
])
def test_fails_closed(text, earlier):
    with pytest.raises((pubmed.Untranslatable, ovid.StrategyError)):
        one(text, *earlier)


def test_empty_strategy():
    with pytest.raises(ovid.StrategyError):
        ovid.parse([])


def test_a_line_that_cannot_be_read_stops_the_search_even_if_unused():
    with pytest.raises(pubmed.Untranslatable, match="line 1 cannot be read"):
        pubmed.translate(["junk.zz.", "aaaa.ti.", "2 or 2"])


# ---- recall-safe rules ------------------------------------------------

def test_adjacency_becomes_proximity_when_plain():
    assert q("(renal adj3 failure).ti,ab.") == '"renal failure"[tiab:~2]'


def test_adjacency_with_wildcard_widens_to_and():
    query, notes = one("(macul$ adj3 degener$).tw.")
    assert query == "(macul*[tiab] AND degener*[tiab])"
    assert any("widened to AND" in n.text for n in notes)


def test_short_stem_dropped_only_where_that_widens():
    assert q("(ve* adj thromb*).tw.") == "thromb*[tiab]"
    with pytest.raises(pubmed.Untranslatable):
        q("(thrombus or ve*).tw.")


def test_excluded_side_is_narrowed_never_widened():
    query, notes = one("1 not (ocular hypertens$).ti.", "aaaa.ti.")
    assert query == '(aaaa[ti] NOT "ocular hypertens*"[ti])'
    assert any(n.effect == "exclusion narrowed" for n in notes)
    # An exclusion PubMed cannot express safely is dropped, not widened.
    assert q("1 not (renal adj3 failure).ti,ab.", "aaaa.ti.") == "aaaa[ti]"
    assert q("1 not pig.mp.", "aaaa.ti.") == "aaaa[ti]"


def test_double_negation_is_wanted_again():
    query = q("1 not (2 not 3)", "aaaa.ti.", "bbbb.ti.", "cc$ dddd.ti.")
    assert query.startswith("(aaaa[ti] NOT ")


def test_title_and_keyword_never_widens_to_abstract():
    query = q("asthma.ti,kf.")
    assert query == "(asthma[ti] OR asthma[ot])" and "tiab" not in query


def test_optional_character_wildcard():
    assert q("randomi?ed.ab.") == "randomi*[tiab]"
    query = q("p?ediatric.ti.")
    assert "pediatric[ti]" in query and "paediatric[ti]" in query
    assert "intra-ocular[ti]" in q("intra?ocular.ti.")


# ---- benchmark strategies --------------------------------------------

def test_every_development_topic_translates_or_says_why():
    translated, refused = [], []
    for name, topic in TOPICS.items():
        try:
            query, _ = pubmed.translate(topic["query_lines"])
        except pubmed.Untranslatable as error:
            assert "line" in str(error)
            refused.append(name)
        else:
            assert query.count("(") == query.count(")")
            assert "$" not in query and "?" not in query and "#" not in query
            translated.append(name)
    assert refused == ["CD007868", "CD012521", "CD012930"]  # faults in the files
    assert len(translated) == 17


# ---- lint ------------------------------------------------------------

def test_lint_finds_real_faults_in_benchmark_copy():
    findings = lint.lint(TOPICS["CD012930"]["query_lines"])
    messages = {(f["line"], f["level"]) for f in findings}
    assert (18, "error") in messages                      # or/11-77
    assert (12, "warning") in messages                    # randomised or randomised


def test_lint_unused_and_duplicate():
    findings = lint.lint(["aaaa.ti.", "bbbb.ti.", "1 or 1"])
    assert any(f["line"] == 2 and "never used" in f["message"] for f in findings)
    assert any(f["line"] == 3 and "2 times" in f["message"] for f in findings)


def test_lint_clean():
    assert lint.lint(["aaaa.ti.", "bbbb.ti.", "1 and 2"]) == []


def test_entry_date_covers_both_pubmed_dates():
    query = q("limit 1 to ED=20170101-20181231", "aaaa.ti.")
    assert "[edat]" in query and "[dcom]" in query and " OR " in query
    excluded = q("2 not 3", "aaaa.ti.", "bbbb.ti.", "limit 1 to ED=20170101-20181231")
    assert "[edat]" in excluded and " AND (\"2017/01/01\"[dcom]" in excluded


def test_one_letter_words_are_kept():
    assert q("(vitamin d).kw.") == "(vitamin[ot] AND d[ot])"


def test_drug_action_is_added_only_where_it_widens():
    query = q("1 not exp Anti-Bacterial Agents/", "aaaa.ti.")
    assert "[pa]" not in query
    assert "[pa]" not in q("exp *Neoplasms/")
    assert "[pa]" not in q("exp Thrombosis/pc")


@pytest.mark.parametrize("line", ['"beta(2)gpi".ti,ab.', '"beta(2)gpi".mp.', '"beta(2)gpi".ti.'])
def test_brackets_inside_a_word_never_reach_pubmed_unquoted(line):
    query, _ = pubmed.translate([line])
    unquoted = re.sub(r'"[^"]*"', "", query)
    assert "(2)" not in unquoted and "gpi" in query
