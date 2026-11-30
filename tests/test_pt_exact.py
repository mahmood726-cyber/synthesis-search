"""The experiment's variant: only a wanted .pt. term changes."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import pt_exact  # noqa: E402
from allsearch import pubmed  # noqa: E402


def exact(*lines):
    return pt_exact.translate(pt_exact.Exact, list(lines), {})


def test_a_wanted_publication_type_is_searched_exactly():
    assert exact("controlled clinical trial.pt.") == '"controlled clinical trial"[pt:noexp]'
    assert exact("randomi$.pt.") == '"randomi*"[pt:noexp]'


def test_nothing_else_changes_and_the_translator_is_restored():
    lines = ["asthma.ti.", "letter.pt.", "1 not 2"]
    assert exact(*lines) == pubmed.translate(lines)[0]
    assert exact("asthma.ti.") == "asthma[ti]"
    assert pubmed.Compiler is pt_exact.BASE


def test_totals_add_up():
    row = {"newly_lost": 2, "records_before": 10, "records_after": 7, "included_before": 3,
           "included_after": 2}
    total = pt_exact.totals([row, dict(row, newly_lost=0)])
    assert (total["newly_lost"], total["strategies_losing"], total["included_lost"]) == (2, 1, 2)
