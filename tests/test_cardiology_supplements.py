"""Reading search strategies from a supplementary HTML file. Synthetic pages only."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import cardiology_supplements as supplements  # noqa: E402

STRATEGY = ["1 exp Heart Failure/", "2 heart failure.tw.", "3 or/1-2", "4 diet*.tw.",
            "5 3 and 4"]


def page(*sections):
    body = "".join(f"<p><b>{name}</b>   ______</p><p>{'<br>'.join(lines)} </p>"
                   for name, lines in sections)
    return ("<html><head><style>p{}</style><title>x</title></head><body>"
            f"<script>1 exp evil/</script><h1>Search strategies</h1>{body}</body></html>")


def test_lines_follow_breaks_and_hidden_text_is_ignored():
    lines = supplements.html_lines(page(("Platform/database: Ovid MEDLINE&reg; ALL", STRATEGY)))
    assert all(line in lines for line in STRATEGY)
    assert not any("evil" in line or "p{}" in line for line in lines)


def test_only_the_medline_strategy_is_taken():
    longer = [*STRATEGY, "6 animals/", "7 5 not 6"]
    found = supplements.medline_strategies(page(
        ("Platform/database: Ovid MEDLINE ALL", STRATEGY),
        ("Platform/database: Ovid Embase", longer)))
    assert [f["lines"] for f in found] == [STRATEGY]


def test_tables_and_preformatted_text_give_lines():
    rows = "".join(f"<tr><td>{x.split(' ', 1)[0]}</td><td>{x.split(' ', 1)[1]}</td></tr>"
                   for x in STRATEGY)
    table = f"<h2>MEDLINE (Ovid)</h2><table>{rows}</table>"
    assert supplements.medline_strategies(table)[0]["lines"] == STRATEGY
    preformatted = "<h2>Ovid MEDLINE</h2><pre>" + "\n".join(STRATEGY) + "</pre>"
    assert supplements.medline_strategies(preformatted)[0]["lines"] == STRATEGY


def test_the_pilot_is_left_out(tmp_path, capsys):
    (tmp_path / f"{supplements.PILOT}.html").write_text(page(), encoding="utf-8")
    assert supplements.main(["--folder", str(tmp_path)]) == 2
