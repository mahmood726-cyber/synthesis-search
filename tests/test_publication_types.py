"""Ovid headings that are publication types or check tags in PubMed. No network.

Measured against PubMed on 2026-12-04: "randomized controlled trial"[mh] finds 0 records and
"randomized controlled trial"[pt] finds 676,416; "animal"[mh] finds 0 and "Animals"[mh] finds 8 million.
Before this fix the 2023 Cochrane RCT filter lost its main term in translation.
"""
import pytest

from allsearch import ovid, pubmed, web


def query(line):
    return web.translation([line])[0]["query"]


@pytest.mark.parametrize("line,want", [
    ("exp randomized controlled trial/", '"randomized controlled trial"[pt]'),
    ("randomized controlled trial/", '"randomized controlled trial"[pt:noexp]'),
    ("Meta-Analysis/", '"Meta-Analysis"[pt:noexp]'),
    ("exp Review/", '"Review"[pt]'),
    ("letter/", '"letter"[pt:noexp]'),
    ("animal/", '"Animals"[mh:noexp]'),
    ("human/", '"Humans"[mh:noexp]'),
])
def test_publication_types_and_check_tags_are_searched_as_pubmed_has_them(line, want):
    assert query(line) == want


def test_a_real_mesh_heading_is_unchanged():
    assert query("exp Asthma/") == '("Asthma"[mh] OR "Asthma"[pa])'


def test_a_publication_type_with_a_subheading_is_left_to_the_ordinary_path():
    assert "[pt]" not in query("review/ae") and "[pt:noexp]" not in query("review/ae")


def test_the_change_is_said_in_the_notes():
    row = web.translation(["exp randomized controlled trial/"])[0]
    assert any("publication type in PubMed" in n.text for n in row["notes"])
    assert "is a publication type in PubMed" in " ".join(web.ROUTINE)  # a usual difference, not a warning


def test_every_listed_publication_type_translates_to_pt_never_mh():
    for name in pubmed.PUBLICATION_TYPES:
        assert "[mh" not in query(f"exp {name}/"), name
