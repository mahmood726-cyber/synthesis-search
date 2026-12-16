from allsearch import report as views
from allsearch import suggest


def report(strategy, blocked_line, study):
    return {"strategy": strategy, "missed": [dict({"pmid": "1"}, **study)],
            "blocks": [{"line": blocked_line, "wanted": True, "blocks": ["1"]}]}


TRIALS = ["infarction.ti,ab.", "randomized controlled trial.pt.", "placebo.ab.", "or/2-3", "1 and 4"]


def test_a_design_filter_is_told_apart_from_a_topic_line():
    assert suggest.trial_filters(TRIALS) == {2, 4, 5}
    assert suggest.trial_filters(["exp Trial Design/", "asthma.pt.", "1 or 2"]) == set()


def test_no_headings_are_offered_for_a_trial_filter():
    r = report(TRIALS, 4, {"title": "", "keywords": "", "abstract": "", "mesh": ["Cognition"]})
    card = views._suggestions(r)
    assert "Line 4 stops 1 known study. It is a trial filter" in card and "Cognition" not in card


def test_trial_types_written_as_words_in_any_field_are_a_filter():
    lines = ["asthma.ti,ab.", "(randomized controlled trial or placebo or groups).af.", "1 and 2"]
    assert suggest.trial_filters(lines) == {2, 3}


def test_no_headings_are_offered_for_a_limit_line():
    lines = ["asthma.ti,ab.", "limit 1 to yr=2012-2018"]
    card = views._suggestions(report(lines, 2, {"title": "", "keywords": "", "abstract": "", "mesh": ["Cognition"]}))
    assert "Line 2 stops 1 known study. It is a limit" in card and "Cognition" not in card
