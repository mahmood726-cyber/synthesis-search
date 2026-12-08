"""Command line: serve, lint, translate, xray, export, diff, benchmark."""
import argparse
import json
import re
import sys
from pathlib import Path

from . import (diff, eutils, export, headings, inputs, lint, ovid, pubmed, report, stats,
               web, xray)

ROOT = Path(__file__).resolve().parents[1]
BENCHMARK = ROOT / "data" / "benchmark" / "clef2019-intervention-dev.json"


def read_text(path):
    """A file as UTF-8, or as UTF-16 when it opens with that encoding's mark."""
    data = Path(path).read_bytes()
    utf16 = data[:2] in (b"\xff\xfe", b"\xfe\xff")
    try:
        return data.decode("utf-16" if utf16 else "utf-8-sig")
    except UnicodeDecodeError as error:
        raise ValueError(f"{path} is not UTF-8 text: save it as UTF-8 and try again") from error


def read_strategy(path):
    text = read_text(path)
    lines = inputs.strategy_lines(text)
    if inputs.headers_removed(text):
        print("note: header lines above line 1 were left out", file=sys.stderr)
    if inputs.notes_removed(text):
        print("note: lines holding only a note in square brackets were left out",
              file=sys.stderr)
    if inputs.counts_removed(text):
        print("note: a result count was removed from the end of every line",
              file=sys.stderr)
    return lines


def topic(name):
    data = json.loads(BENCHMARK.read_text(encoding="utf-8"))
    for item in data["topics"]:
        if item["id"] == name:
            return item
    raise ValueError(f"no benchmark topic {name!r}")


def load(args):
    if args.topic:
        item = topic(args.topic)
        return item["query_lines"], item["included"], f"{item['id']}: {item['title']}"
    seeds = read_pmids(args.seeds) if getattr(args, "seeds", None) else []
    return read_strategy(args.strategy), seeds, Path(args.strategy).stem


def read_pmids(path):
    return inputs.pmids(read_text(path), str(path))


def run_benchmark(args):
    """Recall of included studies for every development topic that translates."""
    data = json.loads(BENCHMARK.read_text(encoding="utf-8"))
    client = eutils.PubMed(budget=args.budget)
    rows = []
    for item in data["topics"]:
        row = {"id": item["id"], "title": item["title"],
               "original_records": item["original_result_count"]}
        try:
            compiler, query, records, _, mesh = headings.search(
                client, ovid.parse(item["query_lines"]))
            row.update(records=records, notes=len(compiler.notes), mesh=mesh)
            known = client.matching(None, item["included"])
            found = client.matching(query, sorted(known, key=int))
            row.update(status="run", included=len(item["included"]), in_pubmed=len(known),
                       found=len(found), missed=sorted(known - found, key=int))
        except pubmed.Untranslatable as error:
            row.update(status="not translated", reason=str(error))
        except eutils.PubMedError as error:
            row.update(status="failed", reason=str(error))
        rows.append(row)
        print(row["id"], row["status"], row.get("found", ""), "/", row.get("in_pubmed", ""),
              row.get("records", ""), row.get("reason", ""))
    ran = [r for r in rows if r["status"] == "run"]
    totals = {"topics": len(rows), "run": len(ran),
              "found": sum(r["found"] for r in ran),
              "in_pubmed": sum(r["in_pubmed"] for r in ran),
              "included_all_topics": sum(len(t["included"]) for t in data["topics"]),
              "requests": client.used}
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "benchmark-dev.json").write_text(
        json.dumps({"commit": data["commit"], "totals": totals, "topics": rows}, indent=1) + "\n",
        encoding="utf-8", newline="\n")
    print(json.dumps(totals))
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(prog="allsearch", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("lint", "translate", "xray"):
        sub = commands.add_parser(name)
        source = sub.add_mutually_exclusive_group(required=True)
        source.add_argument("--strategy", help="text file, one Ovid line per row")
        source.add_argument("--topic", help="development benchmark topic id")
        if name == "xray":
            sub.add_argument("--seeds", help="text file of PMIDs known to be relevant")
            sub.add_argument("--detail", action="store_true",
                             help="measure what each OR part contributes (more requests)")
            held = sub.add_mutually_exclusive_group()
            held.add_argument("--holdout", help="PMIDs kept back to test the search")
            held.add_argument("--hold-back", type=float, metavar="FRACTION",
                              help="keep this share of the known studies back, e.g. 0.3")
            sub.add_argument("--reveal-holdout", action="store_true",
                             help="list missed held-back studies (they stop being a test)")
            sub.add_argument("--line-counts", action="store_true",
                             help="record the count for every line (one request each)")
            sub.add_argument("--budget", type=int, default=100)
            sub.add_argument("--out", default=ROOT / "reports" / "xray")
    saver = commands.add_parser("export", help="save every PubMed record of a strategy")
    source = saver.add_mutually_exclusive_group(required=True)
    source.add_argument("--strategy", help="text file, one Ovid line per row")
    source.add_argument("--topic", help="development benchmark topic id")
    saver.add_argument("--out", required=True, help="new file to write")
    saver.add_argument("--format", choices=sorted(export.FORMATS), default="nbib")
    saver.add_argument("--budget", type=int, default=100)
    local = commands.add_parser("serve", help="open the search page on this computer")
    local.add_argument("--port", type=int, default=8000)
    compare = commands.add_parser("diff", help="compare two saved X-ray runs")
    compare.add_argument("first")
    compare.add_argument("second")
    bench = commands.add_parser("benchmark")
    bench.add_argument("--budget", type=int, default=100)
    bench.add_argument("--out", default=ROOT / "reports")
    args = parser.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    try:
        if args.command == "serve":
            return web.serve(args.port)
        if args.command == "benchmark":
            return run_benchmark(args)
        if args.command == "diff":
            first, second = (json.loads(Path(p).read_text(encoding="utf-8"))
                             for p in (args.first, args.second))
            print(diff.diff(first, second))
            return 0
        lines, seeds, title = load(args)
        if args.command == "export":
            out = Path(args.out)
            if out.exists():
                raise ValueError(f"{out} already exists; give a new file name")
            for note in pubmed.translate(lines)[1]:
                if note.dropped or note.effect == "may lose records":
                    print(f"not as written: line {note.line}: {note.text}", file=sys.stderr)
            text, count = export.export(eutils.PubMed(budget=args.budget), lines, args.format)
            with open(out, "x", encoding="utf-8", newline="\n") as handle:
                handle.write(text)
            print(f"saved {count:,} records to {out}")
            return 0
        if args.command == "lint":
            findings = lint.lint(lines)
            for f in findings:
                print(f"line {f['line']}: {f['level']}: {f['message']}")
            print(f"{len(findings)} finding(s)")
            return 1 if any(f["level"] == "error" for f in findings) else 0
        if args.command == "translate":
            query, notes = pubmed.translate(lines)
            print(query)
            for note in notes:
                print(f"line {note.line}: {note.effect}: {note.text}", file=sys.stderr)
            for f in lint.lint(lines):
                print(f"line {f['line']}: {f['level']}: {f['message']}", file=sys.stderr)
            return 0
        held = read_pmids(args.holdout) if args.holdout else []
        if args.hold_back is not None:
            seeds, held = stats.hold_back(seeds, args.hold_back)
        result = xray.xray(lines, seeds, eutils.PubMed(budget=args.budget),
                           detail=args.detail, title=title, held_out=held,
                           reveal=args.reveal_holdout, line_counts=args.line_counts)
        out = Path(args.out)
        out.mkdir(parents=True, exist_ok=True)
        stem = re.sub(r"[^A-Za-z0-9_-]+", "-", args.topic or title)
        (out / f"{stem}.json").write_text(json.dumps(result, indent=1) + "\n",
                                          encoding="utf-8", newline="\n")
        (out / f"{stem}.html").write_text(report.render(result), encoding="utf-8", newline="\n")
        known = result["known"]
        print(f"{result['status']}: {result['records']:,} records; "
              f"{len(known['found'])} of {known['in_pubmed']} known studies found; "
              f"{result['requests']} requests; {out / (stem + '.html')}")
        return 0 if result["status"] == "complete" else 1
    except (ValueError, eutils.PubMedError, OSError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
