"""Guards on the one-time held-out run. Synthetic data only: Testing files stay unread."""
import datetime as dt
import subprocess
import sys
from pathlib import Path

import pytest

from allsearch import eutils, fidelity as measure_module

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import benchmark  # noqa: E402
import fidelity  # noqa: E402
import heldout  # noqa: E402


def protocol(agreed, commit):
    return f"| Item | Value |\n|---|---|\n| Translator commit | {commit} |\n| Pass mark agreed | {agreed} |\n"


def test_the_committed_protocol_is_not_yet_runnable():
    text = heldout.PROTOCOL.read_text(encoding="utf-8")
    if "not yet" not in text.split("## Outcomes")[0]:
        pytest.skip("the protocol has since been frozen")
    with pytest.raises(ValueError):
        heldout.frozen_commit(text)


@pytest.mark.parametrize("agreed,commit", [
    ("not yet agreed", "abc1234"), ("2026-11-28", "not yet frozen"), ("", "abc1234")])
def test_unfrozen_protocol_is_refused(agreed, commit):
    with pytest.raises(ValueError):
        heldout.frozen_commit(protocol(agreed, commit))


def test_frozen_protocol_gives_the_commit():
    assert heldout.frozen_commit(protocol("2026-11-28", "`abc1234`")) == "abc1234"


def test_missing_row_is_refused():
    with pytest.raises(ValueError):
        heldout.frozen_commit("no table here")


def repository(tmp_path):
    def git(*args):
        return subprocess.run(["git", "-C", str(tmp_path), "-c", "user.name=t",
                               "-c", "user.email=t@example.invalid",
                               "-c", "core.hooksPath=no-hooks", *args],
                              check=True, capture_output=True, text=True).stdout.strip()
    git("init", "-q")
    (tmp_path / "allsearch").mkdir()
    (tmp_path / "allsearch" / "a.py").write_text("x = 1\n", encoding="utf-8")
    git("add", "-A")
    git("commit", "-q", "-m", "one")
    return git("rev-parse", "HEAD")


def test_unchanged_translator_passes_and_any_change_fails(tmp_path):
    commit = repository(tmp_path)
    heldout.unchanged(tmp_path, commit)
    (tmp_path / "other.txt").write_text("outside the translator", encoding="utf-8")
    heldout.unchanged(tmp_path, commit)
    extra = tmp_path / "allsearch" / "new.py"
    extra.write_text("y = 2\n", encoding="utf-8")
    with pytest.raises(ValueError):
        heldout.unchanged(tmp_path, commit)
    extra.unlink()
    (tmp_path / "allsearch" / "a.py").write_text("x = 2\n", encoding="utf-8")
    with pytest.raises(ValueError):
        heldout.unchanged(tmp_path, commit)
    with pytest.raises(ValueError):
        heldout.unchanged(tmp_path, "0000000")


def test_development_topics_are_excluded():
    data = {"topics": [{"id": "A"}, {"id": "B"}]}
    out = heldout.eligible(data, {"topics": [{"id": "A"}]})
    assert [t["id"] for t in out["topics"]] == ["B"]
    assert out["excluded_as_development"] == ["A"]


def summary(**changes):
    base = {"topics": 10, "measured": 9, "not_finished": 0,
            "median_share": 0.995, "share_of_topics_at_floor": 1.0}
    return dict(base, **changes)


@pytest.mark.parametrize("changes,expected", [
    ({}, "passed"), ({"median_share": 0.98}, "fell short"),
    ({"share_of_topics_at_floor": 0.89}, "fell short"),
    ({"share_of_topics_at_floor": 0.90}, "passed"), ({"measured": 7}, "fell short"),
    ({"measured": 0, "median_share": None, "share_of_topics_at_floor": None}, "fell short"),
    ({"not_finished": 1}, "incomplete")])
def test_verdict(changes, expected):
    assert heldout.verdict(summary(**changes)) == expected


def test_pass_mark_matches_the_protocol_text():
    text = heldout.PROTOCOL.read_text(encoding="utf-8")
    assert ("0.99, at least 9 in 10 translated topics at 0.90 or above, and at least 4 in 5"
            in " ".join(text.split()))
    assert heldout.PASS_MARK == {"median_share": 0.99, "topics_at_floor": 0.90,
                                 "translated": 0.80}
    assert fidelity.FLOOR == 0.90


def test_topics_at_the_floor_are_counted():
    def ran(share):
        return {"status": "run", "share": share, "retrieved": 1, "original": 1, "widening": None,
                "no_longer_in_pubmed": 0, "included": 0, "included_found": 0}
    out = fidelity.totals([ran(1.0), ran(0.9), ran(0.89), ran(0.2)], 4)
    assert out["share_of_topics_at_floor"] == 0.5 and out["lowest_share"] == 0.2


def test_waits_until_off_peak():
    times = [dt.datetime(2026, 11, 28, 1, 58, tzinfo=dt.timezone.utc)]
    slept = []

    def sleep(seconds):
        slept.append(seconds)
        times[0] += dt.timedelta(seconds=seconds)

    fidelity.wait_for_off_peak(lambda: times[0], sleep)
    assert slept == [60, 60]


def test_untranslated_topics_count_as_zero_in_the_second_median():
    ran = {"status": "run", "share": 1.0, "retrieved": 2, "original": 2, "widening": None,
           "no_longer_in_pubmed": 0, "included": 2, "included_found": 2}
    out = fidelity.totals([ran, {"status": "not translated"}], 2)
    assert out["median_share"] == 1.0 and out["median_share_untranslated_as_zero"] == 0.5
    assert out["median_widening"] is None and out["included_interval"][1] == 1.0


def test_a_translator_crash_is_recorded_not_raised(tmp_path, monkeypatch):
    def broken(lines):
        raise KeyError("boom")
    monkeypatch.setattr(fidelity.pubmed, "translate", broken)
    data = {"commit": "c", "split": "s", "topics": [
        {"id": "A", "title": "a", "query_lines": ["x.ti."], "included": [],
         "original_result_count": 1}]}
    out = fidelity.run(data, {"A": ["1"]}, eutils.PubMed(transport=None, polite=False),
                       tmp_path / "o.json")
    assert out["not_translated"] == 1 and out["not_finished"] == 0


def test_missing_entry_date_leaves_widening_unknown():
    class NoDates:
        def entry_date(self, pmid):
            raise eutils.PubMedError("none")
    assert measure_module._cutoff(NoDates(), {"1", "2"}) is None


def test_stray_relevant_pmids_are_fatal_only_in_development(monkeypatch):
    files = {"s/topics/A": "Topic: A\n\nTitle: t\n\nQuery:\nx.ti.\n\nPids:\n 1\n",
             "s/q.content.2019.qrels": "A 0 1 1\nA 0 2 1\n",
             "s/q.abs.2019.qrels": "A 0 1 1\n"}

    def git(repo, command, *args):
        if command == "rev-parse":
            return "c\n"
        if command == "ls-tree":
            return "\n".join(files)
        return files[args[-1].split(":", 1)[1]]

    monkeypatch.setattr(benchmark, "_git", git)
    with pytest.raises(ValueError):
        benchmark.build("r", split="s")
    row = benchmark.build("r", split="s", role="held-out")["topics"][0]
    assert row["included"] == ["1"] and row["included_outside_results"] == 1
