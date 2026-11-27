"""Validate the source register and render docs/source-register.md from it.

data/sources.json is the only place access decisions are recorded.
"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REGISTER = ROOT / "data" / "sources.json"
DOC = ROOT / "docs" / "source-register.md"
FIELDS = ("id", "name", "group", "route", "evidence", "terms", "rules", "ask")
AUTOMATED = ("index", "live")


def load(path=REGISTER):
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    validate(data)
    return data


def validate(data):
    if not data.get("sources"):
        raise ValueError("register has no sources")
    seen = set()
    for source in data["sources"]:
        name = source.get("id")
        missing = [f for f in FIELDS if f not in source]
        if missing or not name:
            raise ValueError(f"{name!r}: missing fields {missing}")
        if name in seen:
            raise ValueError(f"duplicate source {name!r}")
        seen.add(name)
        if source["route"] not in data["routes"]:
            raise ValueError(f"{name}: unknown route {source['route']!r}")
        if source["evidence"] not in data["evidence_levels"]:
            raise ValueError(f"{name}: unknown evidence level {source['evidence']!r}")
        if not source["rules"]:
            raise ValueError(f"{name}: no rules or finding recorded")
        # Automated access needs terms somebody has seen.
        if source["route"] in AUTOMATED and (source["evidence"] == "none" or not source["terms"]):
            raise ValueError(f"{name}: automated route without any terms")
        if source["route"] == "index" and "max_retention_hours" in source:
            raise ValueError(f"{name}: a retention limit rules out a local index")
    return data


def may_store(data, source_id, hours):
    """May records from this source be kept for this many hours?

    Unknown sources raise. Only index and live sources may be stored at all by
    this check; imports are the user's own files and are handled separately.
    """
    source = next((s for s in data["sources"] if s["id"] == source_id), None)
    if source is None:
        raise KeyError(f"source not in register: {source_id}")
    if source["route"] not in AUTOMATED:
        return False
    limit = source.get("max_retention_hours")
    return limit is None or hours < limit


def render(data):
    lines = [
        "# Source register",
        "",
        f"Generated from `data/sources.json` by `scripts/register.py`. Terms checked "
        f"{data['checked']}. Wording was mostly read through a page reader; verify it "
        "before relying on it or publishing it. This is not legal advice.",
        "",
        "## Routes",
        "",
    ]
    lines += [f"- **{key}**: {text}" for key, text in data["routes"].items()]
    lines += ["", "## Evidence", ""]
    lines += [f"- **{key}**: {text}" for key, text in data["evidence_levels"].items()]
    counts = {key: sum(s["route"] == key for s in data["sources"]) for key in data["routes"]}
    lines += ["", f"## Sources ({len(data['sources'])})", "",
              ", ".join(f"{key} {n}" for key, n in counts.items()) + ".", "",
              "| Source | Route | Evidence | Finding | To ask |", "|---|---|---|---|---|"]
    for s in data["sources"]:
        name = f"[{s['name']}]({s['terms']})" if s["terms"] else s["name"]
        lines.append(f"| {name} | {s['route']} | {s['evidence']} | {s['rules']} | {s['ask']} |")
    return "\n".join(lines) + "\n"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="fail if the document is stale")
    args = parser.parse_args(argv)
    text = render(load())
    if args.check:
        current = DOC.read_text(encoding="utf-8") if DOC.exists() else ""
        if current != text:
            print("docs/source-register.md is stale", file=sys.stderr)
            return 1
        return 0
    DOC.write_text(text, encoding="utf-8", newline="\n")
    print(f"wrote {DOC.name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
