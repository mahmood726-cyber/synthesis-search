import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import seeded  # noqa: E402
import suggest_measure  # noqa: E402

STRATEGY = ["exp Asthma/", "Budesonide/ or Beclomethasone/", "1 and 2"]


def test_a_heading_is_taken_out_of_a_line_or_the_line_is_emptied():
    found = {name: (changed[number - 1], number)
             for changed, number, name, _ in suggest_measure.removals("T1", STRATEGY)}
    assert found["Asthma"] == (suggest_measure.NOTHING, 1)
    assert found["Budesonide"] == ("Beclomethasone/", 2)
    assert found["Beclomethasone"] == ("Budesonide/", 2)


def test_a_heading_named_twice_is_not_used():
    raw = ["Asthma/", "Asthma/ or Cough/", "1 or 2"]
    assert [name for _, _, name, _ in suggest_measure.removals("T1", raw)] == ["Cough"]


def test_position_reads_quoted_and_plain_names():
    found = [(1, 2, [("exp Budesonide/", 2), ('exp "Wounds and Injuries"/', 1)])]
    assert suggest_measure.position(found, "wounds and injuries") == (2, 2)
    assert suggest_measure.position(found, "Cough") == (None, 2)


def test_a_removed_heading_carried_by_the_lost_study_is_given_back():
    """Fake PubMed: study 2 is found only through Budesonide."""
    def transport(endpoint, params):
        if endpoint == "einfo.fcgi":
            return json.dumps({"einforesult": {"dbinfo": [{"dbbuild": "b", "lastupdate": "u"}]}}).encode()
        if endpoint == "efetch.fcgi":
            return (b"<PubmedArticleSet><PubmedArticle><MedlineCitation><PMID>2</PMID><Article><ArticleTitle>t"
                    b"</ArticleTitle></Article><MeshHeadingList><MeshHeading><DescriptorName>Budesonide"
                    b"</DescriptorName></MeshHeading></MeshHeadingList></MedlineCitation></PubmedArticle>"
                    b"</PubmedArticleSet>")
        if params["db"] != "pubmed":
            return json.dumps({"esearchresult": {"count": "0", "idlist": []}}).encode()
        term = params["term"]
        wanted = [p for p in ("1", "2") if f"{p}[uid]" in term]
        needs_budesonide = "Beclomethasone" in term or "Budesonide" in term
        ids = [p for p in wanted if p == "1" or not needs_budesonide or "Budesonide" in term]
        return json.dumps({"esearchresult": {"count": str(len(ids) if wanted else 5), "idlist": ids}}).encode()

    client = seeded.Cached(transport=transport, sleep=lambda s: None)
    item = {"id": "T1", "query_lines": ["Budesonide/ or Beclomethasone/", "asthma.ti.", "1 and 2"],
            "included": ["1", "2"]}
    row = suggest_measure.measure_topic(client, item)
    assert row["heading"] == "Budesonide" and row["lost"] == 1 and row["place"] == 1
    assert suggest_measure.summarise([row])["not_exploded"] == {"removed": 1, "given_back": 1}
