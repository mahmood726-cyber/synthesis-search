from allsearch import lint


def warned(last):
    raw = ["(a or b).tw.", "(c or d).tw.", "(e or f).tw.", last]
    return [f["message"] for f in lint.joins(lint.lint(raw)) if lint.AND_RANGE in f["message"]]


def test_and_over_three_lines_is_warned():
    assert warned("and/1-3") == ["joins lines 1 to 3 with AND, so a record must match every one: "
                                 "if they are alternatives for one idea, use or/1-3"]


def test_or_range_and_two_line_range_are_not():
    assert not warned("or/1-3")
    assert not warned("and/2-3")
    assert not warned("1 and 2 and 3")
