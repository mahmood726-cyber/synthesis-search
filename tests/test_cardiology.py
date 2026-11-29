"""Reading search strategies out of article XML. Synthetic articles only."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import cardiology  # noqa: E402

STRATEGY = ["1 exp Heart Failure/", "2 heart failure.tw.", "3 or/1-2", "4 diet*.tw.",
            "5 3 and 4"]


def article(body, refs=""):
    return f"<article><body>{body}</body><back>{refs}</back></article>".encode()


def test_a_strategy_in_one_paragraph_with_line_separators():
    body = ("<sec><title>Appendix 1. Search strategies</title><sec><title>MEDLINE Ovid</title>"
            f"<p>{chr(0x2028).join(STRATEGY)}</p></sec><sec><title>Embase Ovid</title><p>"
            f"{chr(0x2028).join(STRATEGY)}</p></sec></sec>")
    found = cardiology.read_article(article(body))
    assert found["kind"] == "ovid medline strategy" and len(found["medline"]) == 1
    assert found["medline"][0]["lines"] == STRATEGY
    assert cardiology.translate(found["medline"][0]["lines"])[0] == "translated"


def test_a_table_with_numbers_and_counts_loses_only_the_counts():
    rows = "".join(f"<tr><td>{n}</td><td>{line.split(' ', 1)[1]}</td><td>{n * 100}</td></tr>"
                   for n, line in enumerate(STRATEGY, 1))
    body = ("<table-wrap><caption><title>Ovid MEDLINE search</title></caption><table>"
            f"<tr><th>#</th><th>Query</th><th>Results</th></tr>{rows}</table></table-wrap>")
    found = cardiology.read_article(article(body))
    assert found["medline"][0]["lines"] == STRATEGY


def test_headers_and_notes_around_a_numbered_strategy_are_left_out():
    lines = ["Searched 3 May 2023", *STRATEGY, "Key: / = subject heading"]
    body = "<sec><title>MEDLINE</title>" + "".join(f"<p>{x}</p>" for x in lines) + "</sec>"
    assert cardiology.read_article(article(body))["medline"][0]["lines"] == STRATEGY


def test_one_block_with_two_databases_gives_the_medline_one():
    longer = [*STRATEGY, "6 animals/", "7 5 not 6"]
    text = chr(0x2028).join(["MEDLINE Ovid", *STRATEGY, "Embase Ovid", *longer])
    body = f"<sec><title>Appendix 1. Search strategy</title><p>{text}</p></sec>"
    found = cardiology.read_article(article(body))
    assert [m["lines"] for m in found["medline"]] == [STRATEGY]


def test_other_databases_and_prose_are_not_taken():
    body = ("<sec><title>CINAHL</title><p>" + chr(0x2028).join(STRATEGY) + "</p></sec>"
            "<sec><title>Methods</title><p>We searched MEDLINE.</p><p>The strategy is in "
            "Supplementary Table 1.</p></sec>")
    found = cardiology.read_article(article(body))
    assert found["medline"] == [] and found["kind"] == "points to a supplement"


def test_pubmed_syntax_is_recognised():
    body = ('<sec><title>Search</title><p>("heart failure"[MeSH] OR HFpEF[tiab]) AND '
            "diet[tiab]</p></sec>")
    assert cardiology.read_article(article(body))["kind"] == "pubmed syntax"


def test_included_studies_come_only_from_the_included_list():
    refs = ("<ref-list><title>References to studies included in this review</title><ref-list>"
            "<title>A 2001</title><ref><pub-id pub-id-type='pmid'>11</pub-id></ref></ref-list>"
            "</ref-list><ref-list><title>References to studies excluded from this review</title>"
            "<ref><pub-id pub-id-type='pmid'>99</pub-id></ref></ref-list>")
    assert cardiology.read_article(article("<p>x</p>", refs))["included"] == ["11"]


def test_a_refusal_keeps_its_reason():
    outcome, reason = cardiology.translate(["1 exp Heart Failure/", "2 heart failure.zz.",
                                            "3 or/1-2"])
    assert outcome == "refused" and "line 2" in reason
