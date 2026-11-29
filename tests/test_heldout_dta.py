"""The second held-out run. Synthetic data only: no real topic file is opened."""
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import benchmark  # noqa: E402
import exposure  # noqa: E402
import heldout  # noqa: E402
import heldout_dta  # noqa: E402

OVID = ["exp Asthma/", "wheez*.ti,ab.", "1 or 2"]


def test_the_committed_protocol_is_not_yet_runnable():
    text = heldout_dta.PROTOCOL.read_text(encoding="utf-8")
    if "Not agreed, not run" not in text:
        pytest.skip("the protocol has since been frozen")
    with pytest.raises(ValueError):
        heldout.frozen_commit(text)


@pytest.mark.parametrize("line", [
    "exp Asthma/", "Asthma/", "Asthma/di", "*Asthma/di, ra", "wheez*.ti,ab.",
    "(wheeze adj3 child).tw.", "or/1-3", "sensitivity.mp.",
    "(exp \"Sensitivity and Specificity\"/)"])
def test_ovid_marks_are_recognised(line):
    assert heldout_dta.not_ovid([line, "1 and 2"]) is None


@pytest.mark.parametrize("lines,reason", [
    (['"Asthma"[Mesh] AND wheeze[tiab]'], "PubMed field tags"),
    (["asthma[Title/Abstract]", "exp Asthma/"], "PubMed field tags"),
    (["asthma AND wheeze", "children OR infants"], "no Ovid"),
    (["asthma and/or wheeze"], "no Ovid")])
def test_other_syntax_is_left_out_with_a_reason(lines, reason):
    assert reason in heldout_dta.not_ovid(lines)


def test_a_bracketed_author_note_is_not_a_pubmed_tag():
    assert heldout_dta.not_ovid(["exp Asthma/", "1 [Block A AND Block B]"]) is None


def test_halves_are_disjoint_stable_and_cover_everything():
    ids = [f"CD9999{n:02}" for n in range(11)]
    scored, sealed = heldout_dta.halves(ids)
    assert (len(scored), len(sealed)) == (6, 5)
    assert not set(scored) & set(sealed) and set(scored + sealed) == set(ids)
    assert heldout_dta.halves(list(reversed(ids))) == (scored, sealed)


def repository(tmp_path, topics):
    def git(*args):
        return subprocess.run(["git", "-C", str(tmp_path), "-c", "user.name=t",
                               "-c", "user.email=t@example.invalid",
                               "-c", "core.hooksPath=no-hooks", *args],
                              check=True, capture_output=True, text=True).stdout.strip()
    git("init", "-q")
    for split, name, lines in topics:
        folder = tmp_path / split / "topics"
        folder.mkdir(parents=True, exist_ok=True)
        body = "not a topic file\n" if lines is None else (
            f"Topic: {name}\nTitle: T\nQuery:\n" + "\n".join(lines) + "\nPids:\n11\n22\n")
        (folder / name).write_text(body, encoding="utf-8", newline="\n")
    for split in {s for s, _, _ in topics}:
        qrels = tmp_path / split / "qrels"
        qrels.mkdir(parents=True, exist_ok=True)
        rows = "".join(f"{n} 0 11 1\n" for s, n, _ in topics if s == split)
        for kind in ("abs", "content"):
            (qrels / f"x.{kind}.2019.qrels").write_text(rows, encoding="utf-8", newline="\n")
    git("add", "-A")
    git("commit", "-q", "-m", "one")
    return git("rev-parse", "HEAD")


def synthetic(tmp_path):
    testing, training = heldout_dta.SPLITS
    ids = [f"CD9999{n:02}" for n in range(12)]
    scored, sealed = heldout_dta.halves(ids)
    kinds = {scored[0]: None, scored[1]: ["asthma[tiab]"]}
    topics = [(testing if n % 2 else training, name, kinds.get(name, OVID))
              for n, name in enumerate(ids)]
    # A sealed file that cannot be parsed proves it is never opened.
    topics = [(s, n, None if n in sealed else lines) for s, n, lines in topics]
    topics += [(heldout_dta.SEEN_SPLITS[0], "CD999950", OVID),
               (training, "CD999950", OVID),
               (heldout_dta.SEEN_SPLITS[1], "CD999951", OVID)]
    return repository(tmp_path, topics), scored, sealed


def test_build_scores_only_unshown_ovid_topics_from_the_scored_half(tmp_path):
    commit, scored, sealed = synthetic(tmp_path)
    data = heldout_dta.build(tmp_path, commit, shown={scored[2]: []})
    assert [t["id"] for t in data["topics"]] == scored[3:]
    assert data["excluded_as_shown"] == [scored[2]]
    assert [r["id"] for r in data["unreadable"]] == [scored[0]]
    assert [r["id"] for r in data["excluded_not_ovid"]] == [scored[1]]
    assert data["excluded_as_intervention"] == ["CD999950"]
    assert data["sealed_half"] == sealed
    originals = heldout_dta.originals(tmp_path, data)
    assert set(originals) == set(scored[3:]) and originals[scored[3]] == ["11", "22"]


def test_a_bad_file_is_still_fatal_unless_collected(tmp_path):
    split = heldout_dta.SPLITS[0]
    commit = repository(tmp_path, [(split, "CD999901", None)])
    with pytest.raises(ValueError):
        benchmark.build(tmp_path, split=split, ref=commit, role="held-out")


def test_a_finished_score_is_not_run_again(tmp_path):
    out = tmp_path / "r.json"
    assert not heldout_dta.already_scored(out)
    out.write_text(json.dumps({"totals": {"not_finished": 2}}), encoding="utf-8")
    assert not heldout_dta.already_scored(out)
    out.write_text(json.dumps({"totals": {"not_finished": 0}}), encoding="utf-8")
    assert heldout_dta.already_scored(out)


def session(tmp_path, *texts):
    rows = [{"timestamp": f"2026-11-2{n}T10:00:00.000Z", "message": {"content": [
        {"type": "tool_result", "content": text}]}} for n, text in enumerate(texts, 1)]
    (tmp_path / "abcdefgh-1.jsonl").write_text(
        "".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    return tmp_path


def test_exposure_finds_each_way_of_showing_a_topic(tmp_path):
    # The IDs are built here so that this file itself never matches the patterns.
    a, b, c, d, e = (f"CD9999{n}" for n in (61, 62, 63, 64, 65))
    folder = session(
        tmp_path,
        f"Topic: {a}\n\nTitle: x\n\nQuery:\nexp X/",
        f"x/topics/{b}:exp Asthma/",
        f"== x/Testing/DTA/topics/{c}\nTopic",
        json.dumps({"id": d, "title": "x", "query_lines": []}),
        f"x/Testing/DTA/topics/{e}\n",
        f"Topic: {a}\nQuery:")
    shown = exposure.shown_topics(folder)
    assert set(shown) == {a, b, c, d}  # a name in a file listing is not contents
    assert shown[a][:2] == ["2026-11-21T10:00:00", "abcdefgh"]


def test_exposure_refuses_when_there_is_nothing_to_check(tmp_path):
    with pytest.raises(ValueError):
        exposure.shown_topics(tmp_path)
