"""Ovid's word rules applied on this computer: a record goes only if it cannot match."""
import pytest

from allsearch import eutils, ovid, refine


def record(ti="", ab="", kw=(), mh=(), nm=(), ot=""):
    return {"ti": [ti], "ab": [ab], "ot": [ot], "kw": list(kw), "mh": list(mh), "nm": list(nm)}


def verdict(lines, rec):
    return refine.matches(ovid.parse(lines if isinstance(lines, list) else [lines]), rec)


# ---- words and stems -------------------------------------------------------

@pytest.mark.parametrize("line, text, expected", [
    ("surg*.ti.", "Surgical repair", True),
    ("surg$.ti.", "Surgery", True),
    ("surg*.ti.", "A resurgence", False),
    ("child$3.ti.", "childish play", True),
    ("child$3.ti.", "childhoods", False),
    ("colo?r.ti.", "colour", True),
    ("colo?r.ti.", "color", True),
    ("colo?r.ti.", "colouur", False),
    ("wom#n.ti.", "women", True),
    ("wom#n.ti.", "womn", False),
    ('"older adult*".ti.', "Care of older adults", True),
    ('"older adult*".ti.', "Older people and adults", False),
    ("older adult*.ti.", "adults who are older", False),
    ("breast feeding.ti.", "Breast-feeding rates", True),
    ("intra-lesion*.ti.", "Intra lesional therapy", True),
    ("alzheimer's.ti.", "Alzheimer's disease", True),
    ("sjogren.ti.", "Sjögren syndrome", True),
])
def test_words(line, text, expected):
    assert verdict(line, record(ti=text)) is expected


# ---- adjacency --------------------------------------------------------------

@pytest.mark.parametrize("line, text, expected", [
    ("(blood adj3 clot*).ti.", "clots in the blood", True),    # two words between
    ("(blood adj3 clot*).ti.", "clots found in the blood", False),  # three between
    ("(blood adj3 clot*).ti.", "clot of blood", True),         # either order
    ("(blood adj3 clot*).ti.", "blood that may clot", True),
    ("(blood adj3 clot*).ti.", "blood that will later clot", False),
    ("(blood adj clot*).ti.", "blood clotting", True),
    ("(blood adj clot*).ti.", "blood and clotting", False),
    ("((vein* or ven*) adj thromb*).ti.", "deep venous thrombosis", True),
    ("((vein* or ven*) adj thromb*).ti.", "venous and arterial thrombosis", False),
    ("(a1 adj2 b1 adj2 c1).ti.", "a1 x b1 y c1", True),
    ("(a1 adj2 b1 adj2 c1).ti.", "a1 b1 x y z c1", False),
])
def test_adjacency(line, text, expected):
    assert verdict(line, record(ti=text)) is expected


@pytest.mark.parametrize("line, text", [
    ("cta.ti.", "allotransplantation (C.T.A.) offers hope"),
    ("(cta adj offers).ti.", "C.T.A. offers hope"),
    ("t.ti.", "C.T.A. offers hope"),  # the separate letters are still read
])
def test_a_dotted_abbreviation_is_also_read_as_one_word(line, text):
    assert verdict(line, record(ti=text)) is True


def test_adjacency_stays_within_one_field():
    assert verdict("(blood adj3 clot*).ti,ab.", record(ti="blood", ab="clots")) is False
    assert verdict("(blood adj3 clot*).ti,ab.", record(ti="blood", ab="blood clots")) is True


def test_mp_looks_in_headings_substances_and_keywords():
    assert verdict("asthma.mp.", record(mh=["Asthma, Exercise-Induced"])) is True
    assert verdict("aspirin.mp.", record(nm=["Aspirin"])) is True
    assert verdict("(blood adj clot*).mp.", record(kw=["blood clots"])) is True
    assert verdict("(blood adj clot*).mp.", record(ti="blood", kw=["clots"])) is False


# ---- what cannot be told is kept --------------------------------------------

@pytest.mark.parametrize("line", [
    "exp Asthma/", "randomized controlled trial.pt.", "smith.au.", "asthma.af.",
    "drug therapy.fs.", "asthma.hw.",
])
def test_what_this_computer_cannot_judge_is_unknown(line):
    assert verdict(line, record(ti="unrelated")) is None


def test_unknown_parts_keep_a_record_under_or_but_not_against_a_clear_no():
    lines = ["exp Asthma/", "zebra.ti.", "1 or 2"]
    assert verdict(lines, record(ti="unrelated")) is None
    assert verdict(["exp Asthma/", "zebra.ti.", "1 and 2"], record(ti="unrelated")) is False


def test_exclusions_are_left_to_pubmed():
    lines = ["asthma.ti.", "child*.ti.", "1 not 2"]
    assert verdict(lines, record(ti="asthma in children")) is True


def test_a_limit_is_judged_by_the_line_it_limits():
    lines = ["zebra.ti.", "limit 1 to humans"]
    assert verdict(lines, record(ti="unrelated")) is False


def test_an_unreadable_final_line_judges_nothing():
    with pytest.raises(ValueError):
        verdict(["asthma.ti.", "1 and ("], record(ti="asthma"))


# ---- reading PubMed's records -----------------------------------------------

XML = b"""<?xml version="1.0"?><PubmedArticleSet><PubmedArticle><MedlineCitation>
<PMID>11</PMID><Article><ArticleTitle>Blood <i>clots</i></ArticleTitle>
<Abstract><AbstractText Label="AIM">To study.</AbstractText><AbstractText>Veins.</AbstractText>
</Abstract><VernacularTitle>Caillots</VernacularTitle></Article>
<ChemicalList><Chemical><NameOfSubstance>Heparin</NameOfSubstance></Chemical></ChemicalList>
<MeshHeadingList><MeshHeading><DescriptorName>Thrombosis</DescriptorName>
<QualifierName>drug therapy</QualifierName></MeshHeading></MeshHeadingList>
<KeywordList><Keyword>clotting</Keyword></KeywordList></MedlineCitation></PubmedArticle>
</PubmedArticleSet>"""


def test_a_record_is_read_with_every_field_the_rules_need():
    client = eutils.PubMed(transport=lambda *a, **k: XML, sleep=lambda s: None)
    read = client.texts(["11", "12"])
    assert list(read) == ["11"]
    got = read["11"]
    assert got["ti"] == ["Blood clots"] and "Veins." in got["ab"][0] and "AIM" in got["ab"][0]
    assert got["ot"] == ["Caillots"] and got["kw"] == ["clotting"] and got["nm"] == ["Heparin"]
    assert got["mh"] == ["Thrombosis", "drug therapy"]


def test_an_error_reply_is_not_read_as_no_records():
    client = eutils.PubMed(transport=lambda *a, **k: b"<eEfetchResult><ERROR>x</ERROR></eEfetchResult>",
                           sleep=lambda s: None)
    with pytest.raises(eutils.PubMedError):
        client.texts(["11"])


def test_records_pubmed_does_not_send_are_kept():
    lines = ovid.parse(["zebra.ti."])
    kept, removed = refine.split(lines, ["1", "2"], {"1": record(ti="unrelated")})
    assert kept == ["2"] and removed == ["1"]


# ---- asking PubMed about what is not judged here ----------------------------

STRATEGY = ["exp Asthma/", "(blood adj clot*).ti.", "1 or 2", "randomized controlled trial.pt.",
            "3 and 4"]


def test_headings_beside_each_other_are_asked_about_together():
    asked = refine.lookups(ovid.parse(["exp Asthma/", "Lung/", "zebra.ti.", "or/1-3"]))
    assert len(asked) == 2  # each line is its own OR part
    asked = refine.lookups(ovid.parse(["exp Asthma/ or Lung/ or zebra.ti."]))
    assert len(asked) == 1 and isinstance(asked[0], ovid.Bool)


def test_lines_reached_only_through_not_or_not_at_all_are_not_asked_about():
    lines = ovid.parse(["Lung/", "asthma.ti.", "exp Mice/", "2 not 3"])
    assert refine.lookups(lines) == []


def test_an_answer_from_pubmed_settles_what_this_computer_cannot():
    lines = ovid.parse(STRATEGY)
    heading, publication = refine.lookups(lines)
    answers = {heading: {"1"}, publication: {"1", "2", "3"}}
    records = {p: record(ti="unrelated") for p in "123"}
    records["2"] = record(ti="a blood clot")
    kept, removed = refine.split(lines, ["1", "2", "3"], records, answers=answers,
                                 asked={"1", "2", "3"})
    assert kept == ["1", "2"] and removed == ["3"]


def test_a_record_pubmed_was_not_asked_about_stays_unknown():
    lines = ovid.parse(STRATEGY)
    answers = {node: set() for node in refine.lookups(lines)}
    kept, _ = refine.split(lines, ["9"], {"9": record(ti="unrelated")}, answers=answers,
                           asked={"1"})
    assert kept == ["9"]


# ---- one word written two ways ----------------------------------------------

@pytest.mark.parametrize("line, text", [
    ("groups.ti.", "The group's median age"),
    ("groups.ti.", "Both groups\u2019 results"),
    ("alzheimers.ti.", "Alzheimer's disease"),
    ("breastfeeding.ti.", "Breast-feeding rates"),
    ("beta blocker*.ti.", "\u03b2-blockers after infarction"),
    ("tnf alpha.ti.", "TNF-\u03b1 levels"),
    ("anaemia.ti.", "An\u00e6mia in pregnancy"),
    ("(non invasive adj ventilation).ti.", "Non-invasive ventilation"),
])
def test_a_word_written_another_way_still_matches(line, text):
    assert verdict(line, record(ti=text)) is True


def test_joining_words_does_not_invent_neighbours():
    assert verdict("(blood adj clot*).ti.", record(ti="blood - and later a clot")) is False


def test_long_chain_of_line_references_does_not_hit_recursion_limit():
    # The 3 Dec 2026 overnight run logged "maximum recursion depth exceeded" for two topics; 9bab279
    # made line values iterative. A chain far longer than Python's limit must still be judged.
    lines = ["asthma.ti."] + [f"{n} or asthma.ab." for n in range(1, 1500)]
    assert verdict(lines, record(ti="asthma in children")) is True
    assert verdict(lines, record(ti="copd", ab="copd")) is False
