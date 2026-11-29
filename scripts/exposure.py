"""Which CLEF topic files have had their contents shown in a saved Claude Code session?

Prints topic IDs, session and time, never contents. A topic that was shown cannot count
as unseen. It recognises the ways a topic file has been displayed here (whole or from the
top, a search hit, a file header, a saved benchmark row); other ways would be missed, and
sessions on other computers or already deleted cannot be checked.
"""
import argparse
import json
import re
import sys
from pathlib import Path

SESSIONS = Path.home() / ".claude" / "projects"
PATTERNS = (
    ("topic header and query", r"Topic:\s*(CD\d{6})(?=[\s\S]{0,1200}?Query:)"),
    ("line shown by a search", r"topics(?:_train)?[/\\]+(CD\d{6}):[^\n]{3,}"),
    ("file header", r"== \S*topics\S*?(CD\d{6})"),
    ("saved benchmark row", r'"id":\s*"(CD\d{6})"(?=[\s\S]{0,600}?"query_lines")'),
)


def results(line):
    """The text of every tool result and message held on one transcript line."""
    try:
        content = json.loads(line)["message"]["content"]
    except (ValueError, KeyError, TypeError):
        return
    if isinstance(content, str):
        yield content
        return
    for block in content:
        if not isinstance(block, dict):
            continue
        if block.get("type") == "text":
            yield str(block.get("text", ""))
        elif block.get("type") == "tool_result":
            inner = block.get("content", "")
            if isinstance(inner, list):
                inner = "".join(str(b.get("text", "")) for b in inner if isinstance(b, dict))
            yield str(inner)


def shown_topics(sessions=SESSIONS):
    """{topic: [first time shown (UTC), session, how]}; fails when nothing can be checked."""
    files = sorted(Path(sessions).rglob("*.jsonl"))
    if not files:
        raise ValueError(f"no saved sessions under {sessions}: exposure cannot be checked")
    shown = {}
    for path in files:
        with path.open(encoding="utf-8", errors="replace") as handle:
            for line in handle:
                if "CD" not in line:
                    continue
                stamp = re.search(r'"timestamp":\s*"([^"]+)"', line)
                stamp = stamp.group(1)[:19] if stamp else "unknown"
                for text in results(line):
                    for how, pattern in PATTERNS:
                        for found in re.finditer(pattern, text):
                            topic = found.group(1)
                            if topic not in shown or stamp < shown[topic][0]:
                                shown[topic] = [stamp, path.stem[:8], how]
    return shown


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sessions", default=SESSIONS)
    args = parser.parse_args(argv)
    try:
        shown = shown_topics(args.sessions)
    except (ValueError, OSError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    for topic, (stamp, session, how) in sorted(shown.items(), key=lambda kv: kv[1]):
        print(topic, stamp, session, how)
    return 0


if __name__ == "__main__":
    sys.exit(main())
