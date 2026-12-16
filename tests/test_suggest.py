from allsearch import report, suggest

STRATEGY = ["exp Asthma/", "exp Steroids/", "1 and 2"]


def run(missed, blocks):
    return {"strategy": STRATEGY, "repaired_headings": {},
            "missed": [{"pmid": p, "mesh": m} for p, m in missed],
            "blocks": [{"line": line, "wanted": wanted, "blocks": pmids, "text": STRATEGY[line - 1]}
                       for line, wanted, pmids in blocks]}


def test_headings_of_the_stopped_studies_are_counted_and_ranked():
    found = suggest.headings(run(
        [("1", ["Humans", "Budesonide", "Asthma"]), ("2", ["Budesonide", "Beclomethasone", "Male"])],
        [(2, True, ["1", "2"])]))
    assert found == [(2, 2, [("exp Budesonide/", 2), ("exp Beclomethasone/", 1)])]


def test_generic_and_already_named_headings_are_left_out():
    found = suggest.headings(run([("1", ["Humans", "Steroids", "asthma", "Adult"])], [(1, True, ["1"])]))
    assert found == [(1, 1, [])]


def test_exclusions_and_lines_that_stop_nothing_get_no_suggestion():
    assert suggest.headings(run([("1", ["Budesonide"])], [(1, False, ["1"]), (2, True, [])])) == []


def test_a_name_holding_and_is_quoted_so_the_parser_reads_it():
    assert suggest.written("Wounds and Injuries") == 'exp "Wounds and Injuries"/'
    assert suggest.written("Budesonide") == "exp Budesonide/"


def test_the_page_says_nothing_was_changed_and_escapes_names():
    html = report._suggestions(run([("1", ["<b>x"])], [(2, True, ["1"])]))
    assert "<b>x" not in html
    assert "Nothing has been changed" in report._suggestions(run([("1", ["Budesonide"])], [(2, True, ["1"])]))


def test_lines_with_the_same_list_share_it():
    card = report._suggestions(run([("1", ["Budesonide"])], [(1, True, ["1"]), (2, True, ["1"])]))
    assert "Lines 1 and 2 each stop 1 known study" in card and card.count("exp Budesonide/") == 1
