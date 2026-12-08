from allsearch import lint

BLOCKS = ["asthma.ti.", "wheeze.ti.", "exp Asthma/", "or/1-3",
          "steroid.ti.", "exp Steroids/", "or/5-6"]


def messages(lines):
    return [f["message"] for f in lint.lint(lines)]


def alternatives_warned(lines):
    return any("most of them single terms" in m for m in messages(lines))


def test_and_between_alternative_words_is_warned():
    assert alternatives_warned(BLOCKS[:3] + ["and/1-3"])


def test_and_between_concept_blocks_is_not():
    assert messages(BLOCKS + ["4 and 7"]) == []
    inline = ["(a or b).ti.", "(c or d).ti.", "(e or f).ti.", "and/1-3"]
    assert not alternatives_warned(inline)
    assert not alternatives_warned(["asthma.ti.", "steroid.ti.", "1 and 2"])


def test_ending_in_or_between_blocks_is_warned():
    assert lint.ENDS_IN_OR in messages(BLOCKS + ["4 or 7"])


def test_ending_in_or_is_seen_through_a_limit():
    found = lint.lint(BLOCKS + ["4 or 7", 'limit 8 to yr="2000 - 2020"'])
    assert [f["line"] for f in found if f["message"] == lint.ENDS_IN_OR] == [8]


def test_one_block_of_alternatives_may_end_in_or():
    assert lint.ENDS_IN_OR not in messages(BLOCKS[:4])
    assert lint.ENDS_IN_OR not in messages(BLOCKS[:4] + ["wheezy.ti.", "4 or 5"])


def test_the_warning_is_in_the_top_box_not_only_the_list():
    from allsearch import web

    page = web.translation_view(BLOCKS[:3] + ["and/1-3"])
    top = page.split("<table")[0]
    assert "check line(s) 4" in top and "most of them single terms" in top
    assert "The strategy can be searched" not in page
