"""Line counts on the page, trial grouping, guidance, and bounds on hostile input."""
import json
import re
import time

import pytest

from allsearch import eutils, lint, ovid, pubmed, report, studies, web, xray
from test_ui import call, server  # noqa: F401  (pytest fixture)
from test_xray import STRATEGY, client


def test_the_page_counts_every_line_when_asked(server):  # noqa: F811
    form = {"strategy": "\n".join(STRATEGY), "known": ""}
    _, plain = call(server, "/run", form)
    assert "Records for each line" not in plain
    _, counted = call(server, "/run", dict(form, counts="1"))
    assert "Records for each line" in counted
    table = counted.split("Records for each line")[1].split("</table>")[0]
    assert table.count("<tr><td>") == len(STRATEGY)


def test_the_form_remembers_the_choice_and_explains_itself():
    assert "name='counts' value='1' checked" in web.page("", counts=True)
    assert "name='counts' value='1' checked" not in web.page("")
    assert "What to paste" in web.page("") and "What to paste" not in web.page("", form=False)


def test_counting_stops_before_the_request_limit_and_says_so():
    report = xray.xray(STRATEGY, [], client(budget=14), line_counts=True)
    notes = [c["note"] for c in report["receipt"]["line_counts"]]
    assert any("request limit" in n for n in notes) and report["status"] == "complete"


class Papers:
    """A PubMed whose search retrieves only paper 2."""

    def search(self, term, retmax=0):
        return 0, []

    def describe(self, pmids):
        return {}

    def matching(self, query, pmids):
        return {"2"} & set(pmids)


@pytest.mark.parametrize("references,group", [
    ([("1", "RESULT"), ("2", "DERIVED")], "not_retrieved"),
    ([("2", "RESULT"), ("1", "DERIVED")], "retrieved"),
    ([("2", "RESULT"), ("1", "RESULT")], "retrieved"),
    ([("2", "DERIVED"), ("1", "DERIVED")], "retrieved"),
    ([("1", "RESULT")], "not_retrieved"), ([], "no_paper")])
def test_a_trial_is_not_retrieved_when_its_results_paper_was_missed(references, group):
    linked = studies.link(Papers(), "q", [{"nct": "NCT00000001", "references": references}])
    assert [name for name, trials in linked["groups"].items() if trials] == [group]


def test_a_sentence_without_labels_is_questioned():
    found = lint.lint(["aspirin to prevent stroke in older adults"])
    assert any("question or sentence" in f["message"] for f in found)
    assert not lint.lint(['"aspirin to prevent stroke in older adults".ti.'])


@pytest.mark.parametrize("line", [
    "from " + "1" * 60_000, "(" * 600 + "a" + ")" * 600], ids=["long", "deep"])
def test_hostile_lines_are_refused_quickly(line):
    started = time.monotonic()
    assert "too long" in ovid.parse([line])[0].error
    assert time.monotonic() - started < 2


def test_lines_that_double_the_query_are_refused():
    lines = ["a" * 200 + ".ti."] + [f"({n} and {n}) or ({n} not {n})" for n in range(1, 30)]
    started = time.monotonic()
    with pytest.raises(pubmed.Untranslatable, match="too long"):
        pubmed.translate(lines)
    assert time.monotonic() - started < 10


def mesh(count):
    def transport(endpoint, params):
        assert endpoint == "esearch.fcgi", "an incomplete list must not be read further"
        return json.dumps({"esearchresult": {"count": str(count), "idlist": ["1"]}}).encode()
    return eutils.PubMed(transport=transport, sleep=lambda _: None)


def test_an_incomplete_mesh_list_is_not_trusted():
    assert mesh(50).mesh_heading("x") is None
    with pytest.raises(eutils.PubMedError, match="too many"):
        mesh(900).narrower_drug_classes(["x"])

def test_the_results_page_leads_back_to_the_same_search(server):  # noqa: F811
    form = {"strategy": chr(10).join(STRATEGY), "known": chr(10).join(["1", "2"]), "counts": "1",
            "condition": "", "europepmc": ""}
    _, results = call(server, "/run", form)
    assert "Change this search" in results
    back = results.split("action='/translate'")[1].split("</form>")[0]
    kept = {name: value.lstrip() for name, value in
            re.findall(r"<textarea name='([a-z]+)' hidden>(.*?)</textarea>", back, re.S)}
    assert kept["strategy"].split() == " ".join(STRATEGY).split()
    assert kept["known"].split() == ["1", "2"] and kept["counts"] == "1"
    _, again = call(server, "/translate", kept)
    assert "value='1' checked" in again and STRATEGY[0] in again


def test_an_untested_search_says_so_and_counts_read_properly():
    untested = report.render(xray.xray(STRATEGY, [], client()))
    assert "has not been tested" in untested and "held back" not in untested
    assert "None found" in untested and "0 errors" not in untested


def test_one_of_something_is_singular():
    assert report._many(1, "warning") == "1 warning"
    assert report._many(0, "warning") == "0 warnings"
