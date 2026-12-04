"""The re-measure script never touches the protocol reports and starts from files that exist. No network."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import remeasure  # noqa: E402


def test_every_set_starts_from_files_that_exist_and_writes_elsewhere():
    for name, frozen, report in remeasure.SETS:
        assert (ROOT / "data" / "benchmark" / frozen).exists(), frozen
        assert (ROOT / "reports" / report).exists(), report
        assert f"remeasure-{name}.json" != report  # the protocol report is only ever read


def test_the_note_says_this_is_not_an_unseen_test():
    assert "not an unseen test" in remeasure.NOTE
