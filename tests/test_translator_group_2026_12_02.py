"""Translator group from the user review of 2 December 2026."""
import pytest

from allsearch import ovid, pubmed, web


def q(lines):
    return pubmed.translate(lines)


def test_a_year_line_becomes_a_publication_date_range():
    query, notes = q(["asthma.ti,ab.", "2015-2020.yr.", "1 and 2"])
    assert '("2015/01/01"[dp] : "2020/12/31"[dp])' in query
    assert any("publication date [dp]" in n.text for n in notes)


def test_dp_and_a_colon_range_and_a_single_year():
    assert '"2015/01/01"[dp] : "2015/12/31"[dp]' in q(["asthma.ti.", "2015.dp.", "1 and 2"])[0]
    assert '"2010/01/01"[dp] : "2012/12/31"[dp]' in q(["asthma.ti.", "2010:2012.yr.", "1 and 2"])[0]


@pytest.mark.parametrize("bad", ["2015 Jan.dp.", "20x5.yr.", "2020-2015.yr."])
def test_a_date_that_is_not_a_plain_year_is_refused(bad):
    with pytest.raises(pubmed.Untranslatable):
        q(["asthma.ti.", bad, "1 and 2"])


def test_an_excluded_year_is_left_out_and_said_so():
    query, notes = q(["asthma.ti.", "2015.yr.", "1 not 2"])
    assert "dp" not in query
    assert any(n.dropped and "year" in n.text for n in notes)


def test_use_and_freq_lines_get_their_own_message():
    assert "chooses an Ovid database" in ovid.parse(["use ppez"])[0].error
    assert "freq=" in ovid.parse(["asthma.ti.", "freq=2"])[1].error


def test_keyword_fields_are_searched_as_keywords_not_as_tiab():
    query, notes = q(["asthma.tw,kf."])
    assert query == "(asthma[tiab] OR asthma[ot])"
    assert not any("keyword fields searched in PubMed [tiab]" in n.text for n in notes)


def test_the_tiab_note_no_longer_claims_keywords():
    _, notes = q(["asthma.ti,ab."])
    assert all("/keyword fields searched in PubMed [tiab]" not in n.text for n in notes)


def test_the_translation_record_holds_lines_query_and_a_paragraph():
    lines = ["asthma.ti,ab.", "limit 1 to yr=\"2015 - 2020\""]
    rows = web.translation(lines)
    text = web.translation_record(lines, rows)
    assert "Ovid MEDLINE lines as pasted" in text and "asthma[tiab]" in text
    assert "PRISMA-S item 8" in text and "was not run" not in text.split("Paragraph")[0]
    assert "not run when this record was made" in text


def test_the_translation_page_offers_the_record():
    html = web.translation_view(["asthma.ti,ab.", "wheez*.ti,ab.", "1 or 2"])
    assert "Download the translation record" in html and "readonly" in html


def test_the_register_preview_shows_each_ticked_register():
    html = web.register_preview({"condition": "heart failure", "intervention": "sacubitril or valsartan",
                                 "other": ""}, True, True, True)
    assert "ISRCTN" in html and "EU Clinical Trials Register" in html and "EU CTIS" in html
    assert "medicalCondition=heart failure" in html and "|" in html


def test_the_register_preview_is_empty_without_words_and_refuses_bad_ones():
    assert web.register_preview({}, True) == ""
    assert "cannot be sent" in web.register_preview({"other": "(a or b) and c"}, True)


def test_a_field_label_with_no_words_says_so():
    assert "has no word before it" in ovid.parse(["asthma.ti.", ".ab.", "1 and 2"])[1].error


def test_a_condition_gathered_from_only_outside_parts_does_not_loop_forever():
    from allsearch import refine
    parts = (ovid.Heading("Asthma"), ovid.Heading("Wheezing"))
    assert refine._parts(ovid.Bool("or", parts)) == parts


def test_mp_review_words_never_prove_a_record_does_not_match():
    from allsearch import refine
    assert not refine.strict(ovid.Term("systematic review", ("mp",)))
    assert refine.strict(ovid.Term("asthma", ("mp",)))


def test_english_and_human_limits_are_applied_not_dropped():
    query, notes = q(["asthma.ti.", "limit 1 to (english language and humans)"])
    assert query == '(asthma[ti] AND english[la] AND "humans"[mh:noexp])'
    assert not any(n.dropped for n in notes)
    assert any("not yet given MeSH" in n.text for n in notes)


def test_an_unknown_limit_is_still_reported_as_not_applied():
    _, notes = q(["asthma.ti.", "limit 1 to abstracts"])
    assert any(n.dropped and "limit not translated" in n.text for n in notes)
