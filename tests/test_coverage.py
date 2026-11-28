"""Coverage measurement, without the network."""
import json
import re
import sys
from pathlib import Path

import pytest

from allsearch import eutils, europepmc

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import coverage  # noqa: E402

A, B, C = "10.1000/a", "10.1000/b(1)", "10.1000/c"
PUBMED = {"1": [A], "2": []}               # pmid: DOIs on the record
OTHER_IDS, OTHER_DOIS = {"1"}, {A, B}


def pubmed_fake(endpoint, params):
    if endpoint == "esearch.fcgi":
        term = params["term"]
        if "[uid]" in term:
            ids = [p for p in re.findall(r"(\d+)\[uid\]", term) if p in PUBMED]
        else:
            asked = re.findall(r'"([^"]+)"\[aid\]', term)
            ids = [p for p, dois in PUBMED.items() if set(dois) & set(asked)]
        return json.dumps({"esearchresult": {"count": str(len(ids)), "idlist": ids}}).encode()
    articles = "".join(
        f"<PubmedArticle><MedlineCitation><PMID>{p}</PMID></MedlineCitation><PubmedData>"
        "<ArticleIdList>"
        + "".join(f"<ArticleId IdType='doi'>{d.upper()}</ArticleId>" for d in PUBMED[p])
        + "</ArticleIdList><ReferenceList><Reference><ArticleIdList><ArticleId IdType='doi'>"
        f"{C}</ArticleId></ArticleIdList></Reference></ReferenceList></PubmedData>"
        "</PubmedArticle>" for p in params["id"].split(","))
    return f"<PubmedArticleSet>{articles}</PubmedArticleSet>".encode()


def other_fake(params):
    query = params["query"]
    rows = [{"id": p, "source": "MED", "pmid": p}
            for p in re.findall(r"EXT_ID:(\d+)", query) if p in OTHER_IDS]
    rows += [{"id": f"PPR{i}", "source": "PPR", "doi": d.upper()}
             for i, d in enumerate(re.findall(r'DOI:"([^"]+)"', query)) if d in OTHER_DOIS]
    return json.dumps({"hitCount": len(rows), "resultList": {"result": rows}}).encode()


def clients(**kwargs):
    return (eutils.PubMed(transport=pubmed_fake, sleep=lambda _: None, **kwargs),
            europepmc.EuropePMC(transport=other_fake, sleep=lambda _: None))


def review(folder, name, rows):
    path = folder / name / f"{name}_ids.csv"
    path.parent.mkdir(parents=True)
    lines = ["openalex_id,doi,pmid,label_included,label_abstract_included,method"]
    lines += [f",{doi},{pmid},{label},," for pmid, doi, label in rows]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


@pytest.mark.parametrize("row,expected", [
    ({"pmid": "https://pubmed.ncbi.nlm.nih.gov/12/", "doi": "https://doi.org/10.1000/AB"},
     ("12", "10.1000/ab")),
    ({"pmid": "12", "doi": "10.1000/x"}, ("12", "10.1000/x")),
    ({"pmid": "nan", "doi": "nan"}, ("", "")),
    ({"pmid": "12a", "doi": '10.1000/a"b'}, ("", "")),
])
def test_identifiers(row, expected):
    assert coverage.identifiers(row) == expected


def test_each_study_lands_in_one_cell_and_the_method_is_checked(tmp_path):
    url = "https://doi.org/"
    path = review(tmp_path, "R", [
        ("1", url + A, 1), ("1", url + A, "1.0"),       # the same study twice
        ("", url + B, 1),                                # only the other source, by DOI
        ("2", "", 1),                                    # only PubMed
        ("", url + C, 1),                                # neither: a cited DOI does not count
        ("9", "", 0),                                    # not included
    ])
    result = coverage.run([path], *clients(), tmp_path / "c.json")
    row = result["reviews"][0]
    assert (row["rows"], row["studies"], row["without"]) == (5, 4, 0)
    assert row["cells"] == {"both": 1, "only_pubmed": 1, "only_europepmc": 1, "neither": 1}
    assert row["check"] == {"studies": 1, "pubmed": 1, "europepmc": 1}
    page = coverage.markdown(result)
    assert "not only health" in page and "Check on the method" in page


def test_poorly_identified_reviews_are_not_eligible(tmp_path):
    rows = [("1", "", 1)] * 8 + [("", "", 1)] * 2
    path = review(tmp_path, "R", rows)
    first, second = clients()
    result = coverage.run([path], first, second, tmp_path / "c.json")
    assert result["reviews"][0]["status"] == "not eligible"
    assert first.used == 0 and second.used == 0 and result["complete"]


def test_finished_reviews_are_reused_and_a_short_budget_is_reported(tmp_path):
    paths = [review(tmp_path, "R", [("1", "", 1)])]
    out = tmp_path / "c.json"
    coverage.run(paths, *clients(), out)
    again = clients()
    coverage.run(paths, *again, out)
    assert again[0].used == 0 and again[1].used == 0
    result = coverage.run(paths, *clients(budget=0), tmp_path / "d.json")
    assert not result["complete"] and result["stopped"]


def test_wrong_columns_fail(tmp_path):
    path = tmp_path / "x_ids.csv"
    path.write_text("a,b\n1,2\n", encoding="utf-8")
    with pytest.raises(ValueError):
        coverage.read_review(path)


def test_europe_pmc_refuses_a_cut_off_doi_check():
    def many(_):
        return json.dumps({"hitCount": 5000, "resultList": {"result": [
            {"id": str(i), "source": "MED"} for i in range(1000)]}}).encode()
    with pytest.raises(europepmc.EuropePMCError):
        europepmc.EuropePMC(transport=many, sleep=lambda _: None).dois([A])


def test_totals_by_subject_and_reuse_keeps_the_measurement_date(tmp_path):
    paths = [review(tmp_path, "R", [("1", "", 1)]), review(tmp_path, "S", [("2", "", 1)])]
    out = tmp_path / "c.json"
    coverage.run(paths, *clients(), out)
    saved = json.loads(out.read_text(encoding="utf-8"))
    saved["run_at"] = "earlier"
    out.write_text(json.dumps(saved), encoding="utf-8")
    again = clients()
    result = coverage.run(paths, *again, out, {"R": "health", "S": "not"})
    assert again[0].used == 0 and result["run_at"] == "earlier"
    assert result["by_class"]["health"]["cells"]["both"] == 1
    assert result["by_class"]["not"]["cells"]["only_pubmed"] == 1
    assert result["by_class"]["unclear"]["reviews"] == 0
    assert json.loads(out.read_text(encoding="utf-8"))["by_class"]
    page = coverage.markdown(result)
    assert "## By subject" in page and "added after the fact" in page


@pytest.mark.parametrize("classes", [{"R": "health"}, {"R": "health", "S": "medical"}])
def test_every_review_needs_a_known_class(tmp_path, classes):
    paths = [review(tmp_path, "R", [("1", "", 1)]), review(tmp_path, "S", [("2", "", 1)])]
    with pytest.raises(ValueError):
        coverage.run(paths, *clients(), tmp_path / "c.json", classes)
