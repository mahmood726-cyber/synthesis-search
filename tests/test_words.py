from allsearch import report as views
from allsearch import words


def report(strategy, blocked_line, study):
    return {"strategy": strategy, "missed": [dict({"pmid": "1"}, **study)],
            "blocks": [{"line": blocked_line, "wanted": True, "blocks": ["1"]}]}


def test_another_form_of_a_word_in_the_line_and_a_new_title_word():
    r = report(["infarction.ti,ab.", "aspirin.tw.", "1 and 2"], 1,
               {"title": "Coronary occlusion after aspirin", "keywords": "", "abstract": "an infarct was seen"})
    assert words.words(r) == [(1, 1, [("infarct", 1)], [("coronary", 1), ("occlusion", 1)])]


def test_words_the_strategy_already_matches_are_not_offered():
    r = report(["(cardi$ or wom?n).ti,ab."], 1,
               {"title": "Cardiac care for women", "keywords": "", "abstract": ""})
    assert words.words(r) == [(1, 1, [], [("care", 1)])]


def test_abstract_words_are_offered_only_as_other_forms():
    r = report(["diabetes.ti."], 1, {"title": "", "keywords": "", "abstract": "diabetic nephropathy"})
    assert words.words(r) == [(1, 1, [("diabetic", 1)], [])]


def test_the_stem_is_followed_through_line_references():
    r = report(["hypertension.tw.", "exp Hypertension/", "or/1-2"], 3,
               {"title": "Hypertensive adults", "keywords": "", "abstract": ""})
    assert words.words(r)[0][2] == [("hypertensive", 1)]


TRIALS = ["infarction.ti,ab.", "randomized controlled trial.pt.", "placebo.ab.", "or/2-3", "1 and 4"]


def test_a_design_filter_is_told_apart_from_a_topic_line():
    assert words.trial_filters(TRIALS) == {2, 4, 5}
    assert words.trial_filters(["exp Trial Design/", "asthma.pt.", "1 or 2"]) == set()


def test_no_words_are_offered_for_a_trial_filter():
    study = {"title": "Cognitive impairment", "keywords": "", "abstract": ""}
    assert "cognitive" in views._words(report(TRIALS, 1, study))
    assert views._words(report(TRIALS, 4, study)) == ""


def test_no_headings_are_offered_for_a_trial_filter():
    r = report(TRIALS, 4, {"title": "", "keywords": "", "abstract": "", "mesh": ["Cognition"]})
    card = views._suggestions(r)
    assert "Line 4 stops 1 known study. It is a trial filter" in card and "Cognition" not in card
