"""A line of field-less words joined by and/or reads like a sentence, not a search line."""
import pytest

from allsearch import lint

WARNING = "is this a search line, or a question or sentence?"


def warned(line):
    return any(WARNING in f["message"] for f in lint.lint([line]))


@pytest.mark.parametrize("line", [
    "statins and cardiovascular risk in older adults",
    "exercise or physical activity for depression in adults",
    "a single term of six words long here",  # the one-term rule that already existed
])
def test_sentence_like_lines_are_warned(line):
    assert warned(line)


@pytest.mark.parametrize("line", [
    "heart failure or cardiac failure",             # five words
    "statins and cardiovascular risk",              # short
    '"statins and cardiovascular risk in older adults"',  # quoted phrase
    "(statins or fibrates) and cardiovascular risk in adults",  # bracketed
    "statins.ti,ab. and cardiovascular risk in older adults.ti,ab.",  # field tags
    "exp Heart Failure/ or heart failure in older adults",  # heading present
])
def test_ordinary_lines_are_not_warned(line):
    assert not warned(line)
