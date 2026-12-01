"""One list of trials from two registry sources. Invented records only."""
import json
import threading
import urllib.parse
import urllib.request

import pytest
from test_ictrp import export, trial
from test_registry import A, B, TEXT, reg, study, transport, xray_fake

from allsearch import eutils, ictrp, merge, registry, web


def who(*trials):
    return ictrp.parse(export(*trials))


class Client:
    """Papers: 1 carries A, 2 carries the ChiCTR number. The search retrieves 1."""

    carried = {"1": [A], "2": ["CHICTR2000000001"]}

    def search(self, term, retmax=0):
        ids = [p for p, n in self.carried.items() if any(f'"{x}"[si]' in term for x in n)]
        return len(ids), ids

    def matching(self, query, pmids):
        return set(pmids) & {"1"}

    def describe(self, ids):
        return {i: {"title": f"Paper {i}", "year": "2024",
                    "registry_ids": self.carried.get(i, [])} for i in ids}


def ctgov(*studies):
    return reg(transport(list(studies))).search(condition="x")["trials"]


def test_one_trial_in_both_sources_is_listed_once_with_both():
    out = merge.build(Client(), "S", ctgov(study(A)),
                      who(trial(A, "ClinicalTrials.gov"), trial())["trials"])
    assert len(out["trials"]) == 2
    first = out["trials"][0]
    assert {r["source"] for r in first["records"]} == {merge.CTGOV, merge.WHO}
    assert first["group"] == "retrieved" and out["trials"][1]["group"] == "not_retrieved"


def test_a_results_paper_that_is_missed_counts_as_missed():
    found = ctgov(study(A, [("4", "RESULT"), ("5", "BACKGROUND")]))
    [only] = merge.build(Client(), "S", found, [])["trials"]
    assert only["papers"] == ["4", "1"] and only["group"] == "not_retrieved"
    assert only["evidence"]["4"] == {"registry names it as a results paper"}
    assert only["evidence"]["1"] == {"PubMed record carries the trial number"}


def test_a_trial_without_a_paper_is_kept():
    [only] = merge.build(Client(), "S", [], who(trial("ISRCTN00000002", "ISRCTN"))
                         ["trials"])["trials"]
    assert only["group"] == "no_paper"


def test_the_section_escapes_and_states_its_limits():
    html = merge.section(Client(), "S", "ICTRP-Results.xml", who(trial()), None, None)
    assert "<b>title</b>" not in html and "never on titles" in html and "WHO ICTRP" in html


def test_a_failed_registry_search_keeps_the_who_trials():
    broken = reg(lambda url: b"<html>")
    html = merge.section(Client(), "S", "f.xml", who(trial()), {"condition": "x"}, broken)
    assert "is not in this list" in html and "ChiCTR2000000001" in html


def test_a_pubmed_failure_is_said_and_not_hidden():
    broken = eutils.PubMed(transport=lambda *a, **k: b"<html>", sleep=lambda _: None)
    html = merge.section(broken, "S", "f.xml", who(trial()), None, None)
    assert "The list was not built" in html


def test_one_registry_search_serves_both_lists():
    calls = []

    class Counted:
        def search(self, **terms):
            calls.append(terms)
            raise registry.RegistryError("no")

    once = web.Once(Counted())
    for _ in range(2):
        with pytest.raises(registry.RegistryError):
            once.search(condition="x")
    assert len(calls) == 1


@pytest.fixture
def server(tmp_path):
    (tmp_path / "ICTRP-Results.xml").write_bytes(export(trial(B, "ClinicalTrials.gov")))
    srv = web.Server(0, client=lambda: eutils.PubMed(transport=xray_fake, sleep=lambda _: None),
                     registry_client=lambda: reg(transport([study(A)])), downloads=tmp_path)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_address[1]}"
    srv.shutdown()
    srv.server_close()


def post(url, **form):
    with urllib.request.urlopen(url, urllib.parse.urlencode(form).encode(), timeout=20) as r:
        return r.read().decode()


def test_the_search_form_offers_the_export_and_keeps_the_choice(server):
    with urllib.request.urlopen(server + "/", timeout=10) as reply:
        assert "type='checkbox' name='who' value='ICTRP-Results.xml'" in reply.read().decode()
    html = post(server + "/translate", strategy=TEXT, who="ICTRP-Results.xml")
    assert "value='ICTRP-Results.xml' checked>" in html


def test_a_run_with_an_export_shows_one_list(server):
    html = post(server + "/run", strategy=TEXT, known="", condition="asthma",
                who="ICTRP-Results.xml")
    assert "One list of trials" in html and A in html and B in html
    assert "name='who' hidden" in html


def test_a_run_with_a_missing_export_says_so(server):
    html = post(server + "/run", strategy=TEXT, known="", who="../x.xml")
    assert "no longer in your Downloads" in html
