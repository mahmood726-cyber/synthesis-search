"""Search strategies in downloaded Cochrane supplementary files (HTML).

Rules: docs/cardiology-protocol.md. The files are untrusted and only read: nothing in
them is run or followed. Run with `python -I`.
"""
import argparse
import collections
import datetime as dt
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]

import cardiology  # noqa: E402
import fidelity  # noqa: E402  (scripts/fidelity.py)
from allsearch import eutils, headings, ovid, pubmed  # noqa: E402

FOLDER = ROOT / "data" / "external" / "cardio-supplements"
OUT = ROOT / "reports" / "cardiology-supplements.json"
PILOT = "PMC13656298"
MAX_BYTES = 2_000_000
BREAKS = {"br", "p", "div", "li", "tr", "pre", "table", "h1", "h2", "h3", "h4", "h5", "h6"}
HIDDEN = {"script", "style", "svg", "head"}


class _Lines(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.lines, self.current, self.hidden, self.preformatted = [], [], 0, 0

    def end_line(self):
        line = " ".join("".join(self.current).split())
        if line:
            self.lines.append(line)
        self.current = []

    def handle_starttag(self, tag, attrs):
        self.hidden += tag in HIDDEN
        self.preformatted += tag == "pre"
        if tag in BREAKS:
            self.end_line()
        elif tag in ("td", "th"):
            self.current.append(" ")

    def handle_endtag(self, tag):
        self.hidden -= tag in HIDDEN and self.hidden > 0
        if tag in BREAKS:
            self.end_line()
        self.preformatted -= tag == "pre" and self.preformatted > 0

    def handle_data(self, data):
        if self.hidden:
            return
        if not self.preformatted:
            self.current.append(data)
            return
        first, *rest = data.split("\n")
        self.current.append(first)
        for piece in rest:
            self.end_line()
            self.current.append(piece)


def html_lines(text):
    """The visible text of a page as the lines a reader sees."""
    parser = _Lines()
    parser.feed(text)
    parser.close()
    parser.end_line()
    return parser.lines


def medline_strategies(text):
    """Each Ovid MEDLINE strategy in the file, in order."""
    found = []
    for before, part in cardiology.strategy_parts(html_lines(text)):
        if cardiology.looks_ovid(part) and \
                cardiology.database(list(reversed(before))) == "medline":
            found.append({"heading": before[-2:], "lines": part})
    return found


def examine(path, client):
    row = {"pmcid": path.stem}
    raw = path.read_bytes()
    if len(raw) > MAX_BYTES:
        return dict(row, status="not read", reason="larger than the size limit")
    found = medline_strategies(raw.decode("utf-8", "replace"))
    row.update(status="read", strategies=len(found))
    if not found:
        return row
    lines = found[0]["lines"]
    outcome, detail = cardiology.translate(lines)
    row.update(lines=len(lines), translation=outcome)
    if outcome == "refused":
        return dict(row, reason=detail)
    try:
        _, _, records, _, _ = headings.search(client, ovid.parse(detail))
        row["records"] = records
    except (pubmed.Untranslatable, eutils.PubMedError) as error:
        row["run_problem"] = str(error)
    return row


def summary(rows):
    read = [r for r in rows if r["status"] == "read"]
    chosen = [r for r in read if r.get("translation")]
    return {"files": len(rows), "read": len(read), "ovid_medline": len(chosen),
            "translated": sum(r["translation"] == "translated" for r in chosen),
            "ran": sum("records" in r for r in chosen),
            "reasons": collections.Counter(
                r["reason"] for r in chosen if r["translation"] == "refused").most_common()}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--folder", type=Path, default=FOLDER)
    parser.add_argument("--budget", type=int, default=100)
    parser.add_argument("--out", type=Path, default=OUT)
    args = parser.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    try:
        paths = sorted(p for p in args.folder.glob("PMC*.html") if p.stem != PILOT)
        if not paths:
            raise ValueError(f"no search files in {args.folder}")
        client = eutils.PubMed(budget=args.budget)
        rows = []
        for path in paths:
            rows.append(examine(path, client))
            r = rows[-1]
            print(r["pmcid"], r["status"], r.get("strategies", ""), r.get("translation", ""),
                  r.get("records", ""), r.get("reason", r.get("run_problem", ""))[:120],
                  flush=True)
        result = {"run_at": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
                  "code_commit": fidelity.code_commit(), "summary": summary(rows), "files": rows}
        args.out.write_text(json.dumps(result, indent=1, ensure_ascii=False) + "\n",
                            encoding="utf-8", newline="\n")
    except (ValueError, RuntimeError, OSError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    print(json.dumps(result["summary"], ensure_ascii=False), "| requests", client.used)
    return 0


if __name__ == "__main__":
    sys.exit(main())
