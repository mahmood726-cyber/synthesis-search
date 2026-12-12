"""Shapes copied from Ovid, and lines where a line number would be searched as a word."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

from allsearch import inputs, lint, ovid, pubmed

ROOT = Path(__file__).resolve().parents[1]
BASE = ["exp Asthma/", "asthma*.ti,ab.", "1 or 2"]
NUMBERED = [f"{n}     {line} ({n * 1000})" for n, line in enumerate(BASE, 1)]
RULE = "-" * 80

# Made up to follow Ovid's layouts; not copied from a real Ovid session.
PASTES = {
    "saved search history": [
        "Database: Ovid MEDLINE(R) ALL <1946 to December 07, 2026>", "Search Strategy:", RULE,
        *NUMBERED],
    "database name wrapped": [
        "Database: Ovid MEDLINE(R) and Epub Ahead of Print, In-Process <1946 to",
        "December 07, 2026>", "Search Strategy:", RULE, *NUMBERED],
    "title only": ["Ovid MEDLINE ALL", *[f"{n}. {s}" for n, s in enumerate(BASE, 1)]],
    "results table": [
        "#\tSearches\tResults", *[f"{n}\t{s}\t{n * 10}" for n, s in enumerate(BASE, 1)]],
    "results table with type": [
        "#\tSearches\tResults\tType",
        *[f"{n}\t{s}\t{n * 10}\tAdvanced" for n, s in enumerate(BASE, 1)]],
    "quoted email": ["> " + s for s in BASE],
}
# A header must stay, and be refused, when no numbers show that the lines are all there.
KEPT = {
    "unnumbered under a header": ["Search Strategy:", RULE, *BASE],
    "a line missing under a header": ["Search Strategy:", RULE, "2 asthma.ti.", "3 1 or 2"],
}
STRAY = ["> 1 or 2", "| 1 and 2"]
NOTED = ["1 2 or 2", "1 and 2 3", "1 or 2 humans", "1 and type 2 diabetes"]
ALLOWED = ["1 and type 2 diabetes.mp.", '1 and "covid 19"', "1 and asthma", "1 or 2"]


def query(lines):
    return pubmed.translate(inputs.strategy_lines("\n".join(lines)))[0]


@pytest.mark.parametrize("name", PASTES)
def test_paste_reads_as_the_plain_strategy(name):
    assert query(PASTES[name]) == query(BASE)


@pytest.mark.parametrize("name", KEPT)
def test_header_is_not_removed_without_numbers(name):
    with pytest.raises(ValueError):
        query(KEPT[name])


@pytest.mark.parametrize("last", STRAY)
def test_a_copied_mark_is_refused(last):
    parsed = ovid.parse(["exp Asthma/", "asthma.ti.", "wheeze.ti.", last])
    assert parsed[-1].error


@pytest.mark.parametrize("last", ALLOWED)
def test_numbers_in_a_phrase_are_still_read(last):
    assert not ovid.parse(["exp Asthma/", "asthma.ti.", last])[-1].error


@pytest.mark.parametrize("last", NOTED)
def test_a_number_among_words_is_said_on_the_line(last):
    line = ovid.parse(["exp Asthma/", "asthma.ti.", last])[-1]
    assert not line.error
    assert any(note.endswith(ovid.NOT_A_LINE_NUMBER) for note in line.notes)


@pytest.mark.parametrize("last", NOTED)
def test_the_warning_reaches_the_top_box(last):
    found = lint.joins(lint.lint(["exp Asthma/", "asthma.ti.", last]))
    assert [f["line"] for f in found] == [3]


@pytest.mark.parametrize("letter", ["\u0130", "\u0131"])
def test_turkish_i_reads_as_i(letter):
    assert query([f"asthma*.t{letter},ab."]) == query(["asthma*.ti,ab."])


def test_headers_removed_is_counted():
    assert inputs.headers_removed("\n".join(PASTES["saved search history"])) == 3
    assert inputs.headers_removed("\n".join(BASE)) == 0


def test_javascript_reads_the_same():
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    cases = [*PASTES.values(), *KEPT.values(),
             *[["exp Asthma/", "asthma.ti.", "wheeze.ti.", s] for s in STRAY],
             *[["exp Asthma/", "asthma.ti.", s] for s in ALLOWED + NOTED],
             ["trial.\u0130pt."], ["asthma*.t\u0131,ab."]]
    script = """
import { strategyLines, headersRemoved } from "./inputs.js";
import { parse } from "./ovid.js";
let text = "";
for await (const chunk of process.stdin) text += chunk;
console.log(JSON.stringify(JSON.parse(text).map((t) => {
  try {
    const lines = strategyLines(t);
    return [lines, parse(lines).map((l) => [l.error, l.notes]), headersRemoved(t)];
  } catch (e) { return ["refused", e.message]; }
})));
"""
    texts = ["\n".join(c) for c in cases]
    done = subprocess.run([node, "--input-type=module", "-e", script], input=json.dumps(texts),
                          capture_output=True, text=True, encoding="utf-8", cwd=ROOT / "js",
                          timeout=60, check=True)

    def python(text):
        try:
            lines = inputs.strategy_lines(text)
            return [lines, [[l.error, l.notes] for l in ovid.parse(lines)], inputs.headers_removed(text)]
        except ValueError as error:
            return ["refused", str(error)]

    assert json.loads(done.stdout) == [python(t) for t in texts]


@pytest.mark.parametrize("line", ['"heart failure.ti.', 'heart failure" .ti.', 'asthma.ti,ab. or "copd'])
def test_open_quotation_mark_is_named(line):
    assert "quotation mark has no partner" in ovid.parse([line])[0].error


def test_paired_quotation_marks_still_read():
    assert not ovid.parse(['"heart failure".ti,ab.'])[0].error
