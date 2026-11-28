"""Headings PubMed does not recognise, resolved through NCBI MeSH. No network."""
import json
import sys
from pathlib import Path

import pytest

from allsearch import eutils, fidelity, headings, ovid, pubmed, report, xray

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import fidelity as script  # noqa: E402  (scripts/fidelity.py)

OLD, NEW = '"Dental cavity liners"[mh:noexp]', '"Dental Cavity Lining"[mh:noexp]'
STRATEGY = ["Dental cavity liners/"]
LINING = {"1": "descriptor", "2": "descriptor"}  # records indexed under the new heading


def mesh_reply(endpoint, params, records):
    if endpoint == "esearch.fcgi":
        return json.dumps({"esearchresult": {
            "count": str(len(records)), "idlist": list(records)}}).encode()
    result = {"uids": list(records)}
    for uid, (kind, terms) in records.items():
        result[uid] = {"ds_recordtype": kind, "ds_meshterms": terms}
    return json.dumps({"result": result}).encode()


ENTRY = {"68003736": ("descriptor", ["Dental Cavity Lining", "Dental Cavity Liners"])}


def transport(mesh=ENTRY):
    def fake(endpoint, params):
        if params["db"] == "mesh":
            return mesh_reply(endpoint, params, mesh)
        if endpoint == "einfo.fcgi":
            return json.dumps({"einforesult": {"dbinfo": [
                {"dbbuild": "b", "lastupdate": "u"}]}}).encode()
        if endpoint == "efetch.fcgi":
            return (b"<PubmedArticleSet><PubmedArticle><MedlineCitation><PMID>2</PMID>"
                    b"</MedlineCitation><PubmedData><History><PubMedPubDate PubStatus='entrez'>"
                    b"<Year>2018</Year><Month>3</Month><Day>7</Day></PubMedPubDate></History>"
                    b"</PubmedData></PubmedArticle></PubmedArticleSet>")
        term = params["term"]
        uids = [p for p in LINING if f"{p}[uid]" in term]
        warnings = {}
        if OLD in term:
            warnings = {"quotedphrasesnotfound": [OLD]}
        if "[uid]" not in term:
            hit = list(LINING) if NEW in term else []
        elif "dental" in term.lower():
            hit = uids if NEW in term else []
        else:
            hit = uids
        return json.dumps({"esearchresult": {
            "count": str(len(hit)), "idlist": hit[:params["retmax"]],
            "warninglist": warnings}}).encode()
    return fake


def client(mesh=ENTRY, **kwargs):
    return eutils.PubMed(transport=transport(mesh), sleep=lambda _: None, **kwargs)


def test_entry_term_resolves_to_its_heading():
    assert client().mesh_heading("dental cavity liners") == "Dental Cavity Lining"


@pytest.mark.parametrize("mesh", [
    {},                                                             # nothing found
    {"1": ("descriptor", ["Something Else"])},                      # name not among its terms
    {"1": ("supplementary-record", ["X", "Dental cavity liners"])},  # not a heading
    {"1": ("descriptor", ["A", "Dental Cavity Liners"]),
     "2": ("descriptor", ["B", "Dental Cavity Liners"])},           # ambiguous
])
def test_doubtful_matches_are_not_used(mesh):
    assert client(mesh).mesh_heading("Dental cavity liners") is None


@pytest.mark.parametrize("payload", [b"<html>busy</html>", b"{}"])
def test_bad_mesh_reply_fails_closed(payload):
    broken = eutils.PubMed(transport=lambda *_: payload, sleep=lambda _: None)
    with pytest.raises(eutils.PubMedError):
        broken.mesh_heading("x")


def test_translator_uses_the_heading_and_says_so():
    query, notes = pubmed.translate(STRATEGY, headings={"dental cavity liners": "Dental Cavity Lining"})
    assert query == NEW
    assert any("Dental Cavity Lining" in n.text and n.effect == "may add records" for n in notes)


def test_excluded_heading_is_left_alone():
    compiler = pubmed.Compiler(ovid.parse(["asthma.ti.", "Dental cavity liners/", "1 not 2"]),
                               headings={"dental cavity liners": "Dental Cavity Lining"})
    assert OLD in compiler.query() and NEW not in compiler.query()


def test_only_reported_headings_are_looked_up():
    lines = ovid.parse(["Dental cavity liners/", "Asthma/", "liners.ti.", "or/1-3"])
    warnings = {("quotedphrasesnotfound", OLD): None, ("quotedphrasesnotfound", '"liners"[ti]'): None,
                ("quotedphrasesnotfound", '"asthma"[pa]'): None}
    assert headings.reported(lines, warnings) == ["Dental cavity liners"]


TREE = {  # uid: (name, narrower uids in the drug-action tree)
    "1": ("Receptor Antagonists", ["2"]), "2": ("Type 1 Blockers", ["3"]),
    "3": ("Deeper Blockers", [])}


def tree(endpoint, params):
    if endpoint == "esearch.fcgi":
        ids = ["1"] if "receptor antagonists" in params["term"] else []
        return json.dumps({"esearchresult": {"count": str(len(ids)), "idlist": ids}}).encode()
    asked = params["id"].split(",")
    result = {"uids": asked}
    for uid in asked:
        name, children = TREE[uid]
        result[uid] = {"ds_recordtype": "descriptor", "ds_meshterms": [name], "ds_idxlinks": [
            {"treenum": "D27.505.1", "children": [int(c) for c in children]},
            {"treenum": "C14.1", "children": [999]}]}
    return json.dumps({"result": result}).encode()


def test_narrower_drug_classes_are_collected_from_the_drug_tree_only():
    found = eutils.PubMed(transport=tree, sleep=lambda _: None).narrower_drug_classes(
        ["Receptor Antagonists", "Asthma"])
    assert found == {"receptor antagonists": ["Deeper Blockers", "Type 1 Blockers"]}


def test_no_exploded_headings_means_no_lookup():
    assert eutils.PubMed(transport=None, polite=False).narrower_drug_classes([]) == {}


def test_narrower_classes_are_searched_as_actions():
    classes = {"receptor antagonists": ["Type 1 Blockers"]}
    query, notes = pubmed.translate(["exp Receptor Antagonists/"], classes=classes)
    assert '"Type 1 Blockers"[pa]' in query
    assert any("Type 1 Blockers" in n.text for n in notes)
    unexploded, _ = pubmed.translate(["Receptor Antagonists/"], classes=classes)
    assert "Type 1 Blockers" not in unexploded


def test_excluded_headings_get_no_extra_classes():
    compiler = pubmed.Compiler(
        ovid.parse(["asthma.ti.", "exp Receptor Antagonists/", "1 not 2"]),
        classes={"receptor antagonists": ["Type 1 Blockers"]})
    assert "Type 1 Blockers" not in compiler.query()


def test_measure_repairs_and_records_it():
    result = fidelity.measure(STRATEGY, ["1", "2"], client())
    assert result["share"] == 1.0
    assert result["mesh"]["headings"] == {"dental cavity liners": "Dental Cavity Lining"}
    assert result["query_sha256"] != fidelity.stats.digest([OLD])


def test_unresolved_heading_stays_as_written():
    result = fidelity.measure(STRATEGY, ["1", "2"], client({}))
    assert result["share"] == 0.0 and result["mesh"] == {"headings": {}, "classes": {}}


def test_xray_still_flags_the_heading_and_shows_the_repair():
    result = xray.xray(STRATEGY, ["1"], client())
    assert result["records"] == 2 and result["unrecognised"] == [OLD]
    assert result["repaired_headings"] == {"dental cavity liners": "Dental Cavity Lining"}
    assert "Dental Cavity Lining" in report.render(result)


def test_saved_rows_from_before_the_repair_are_measured_again(tmp_path):
    data = {"commit": "c", "split": "s", "topics": [
        {"id": "A", "title": "a", "query_lines": STRATEGY, "included": [],
         "original_result_count": 2}]}
    originals, out = {"A": ["1", "2"]}, tmp_path / "f.json"
    script.run(data, originals, client(), out)
    again = client()
    script.run(data, originals, again, out)
    assert again.used == 0                       # a repaired row is reused
    saved = json.loads(out.read_text(encoding="utf-8"))
    del saved["topics"][0]["mesh"]  # as written by the earlier version
    out.write_text(json.dumps(saved), encoding="utf-8")
    older = client()
    script.run(data, originals, older, out)
    assert older.used > 0
