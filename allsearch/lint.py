"""Find faults in a search strategy without running it."""
from collections import Counter

from . import ovid


UNUSED = "line is never used by the final line"


def references(node):
    return [n.line for n in ovid._walk(node) if isinstance(n, ovid.Ref)] if node else []


def reachable(lines, final):
    table = {line.number: line for line in lines}
    seen, queue = set(), [final]
    while queue:
        number = queue.pop()
        if number not in seen:
            seen.add(number)
            queue.extend(references(table[number].node))
    return seen


def unused(findings):
    """The line numbers the final line never reaches."""
    return [f["line"] for f in findings if f["message"] == UNUSED]


def lint(raw_lines):
    """Return findings as dicts: line, level ("error"|"warning"), message."""
    lines = ovid.parse(raw_lines)
    findings = []

    def add(number, level, message):
        findings.append({"line": number, "level": level, "message": message})

    for line in lines:
        if line.error:
            add(line.number, "error", line.error)
            continue
        for note in line.notes:
            add(line.number, "warning", note)
        node = line.node
        if isinstance(node, ovid.Term) and not node.fields and len(node.text.split()) >= 6 \
                and '"' not in line.text:
            add(line.number, "warning", "searched as separate words in all fields: is this a "
                                        "search line, or a question or sentence?")
        for node in ovid._walk(line.node):
            if isinstance(node, ovid.Bool):
                for part, times in Counter(node.parts).items():
                    if times > 1:
                        what = (f"line {part.line}" if isinstance(part, ovid.Ref)
                                else repr(getattr(part, "text", getattr(part, "name", "a part"))))
                        add(line.number, "warning",
                            f"{what} appears {times} times in the same {node.op.upper()}")
            if isinstance(node, ovid.UnsupportedLimit):
                add(line.number, "warning", f"limit not understood: {node.text}")
    # Which lines feed the final line? Only meaningful if every line was read,
    # because the references of an unreadable line are unknown.
    if not any(line.error for line in lines):
        used = reachable(lines, len(lines))
        for line in lines:
            if line.number not in used:
                add(line.number, "warning", UNUSED)
    return sorted(findings, key=lambda f: (f["line"], f["level"]))
