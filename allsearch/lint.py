"""Find faults in a search strategy without running it."""
import re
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


ENDS_IN_OR = ("the search ends by joining blocks with OR, so any one block is enough on its own: "
              "if they are different ideas, use AND")


def _and_of_alternatives(node, table):
    """A warning if an AND joins what look like alternative words for one idea."""
    if not (isinstance(node, ovid.Bool) and node.op == "and" and len(node.parts) >= 3
            and all(isinstance(p, ovid.Ref) for p in node.parts)):
        return ""
    single = sum(isinstance(table[p.line].node, (ovid.Term, ovid.Heading, ovid.Adj))
                 for p in node.parts)
    if single * 3 < len(node.parts) * 2:
        return ""
    return (f"joins {len(node.parts)} lines with AND, most of them single terms: "
            "if they are alternatives for one idea, use OR")


AND_RANGE = "if they are alternatives for one idea, use or/"


def _and_of_range(node, text):
    """A warning if "and/N-M" joins three or more lines."""
    found = re.match(r"\s*and/([0-9]+)-([0-9]+)", text, re.IGNORECASE)
    if not (found and isinstance(node, ovid.Bool) and node.op == "and"):
        return ""
    first, last = int(found[1]), int(found[2])
    if last - first < 2:
        return ""
    return (f"joins lines {first} to {last} with AND, so a record must match every one: "
            f"{AND_RANGE}{first}-{last}")


def _result_line(table, number):
    """The line that makes the final result, looking through limits and copies."""
    while True:
        node = table[number].node
        if isinstance(node, ovid.Ref):
            number = node.line
        elif isinstance(node, ovid.UnsupportedLimit):
            number = node.child.line
        elif isinstance(node, ovid.Bool) and node.op == "and" \
                and sum(isinstance(p, ovid.Ref) for p in node.parts) == 1:
            number = next(p.line for p in node.parts if isinstance(p, ovid.Ref))
        else:
            return number, node


def _combination(node):
    return isinstance(node, ovid.Not) or (
        isinstance(node, ovid.Bool) and any(isinstance(p, ovid.Ref) for p in node.parts))


def joins(findings):
    """The warnings about how lines are joined: shown at the top, not only in the list."""
    return [f for f in findings
            if f["message"] == ENDS_IN_OR or "most of them single terms" in f["message"]
            or AND_RANGE in f["message"]
            or f["message"].endswith(ovid.NOT_A_LINE_NUMBER)]


def _bare_words(node):
    """Words in a node made only of field-less words joined by and/or/not; None if it holds anything else."""
    if isinstance(node, ovid.Term):
        return None if node.fields else len(node.text.split())
    if isinstance(node, ovid.Bool):
        counts = [_bare_words(part) for part in node.parts]
        return None if None in counts else sum(counts)
    return None


def _bare_sentence(node, text):
    """A line of field-less words joined by and/or, six or more in all, with no quotes or brackets: it
    reads like a sentence. On 2,465 development lines this flagged none (2026-12-10)."""
    return (isinstance(node, ovid.Bool) and (_bare_words(node) or 0) >= 6
            and not any(mark in text for mark in '"('))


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
        if (isinstance(node, ovid.Term) and not node.fields and len(node.text.split()) >= 6
                and '"' not in line.text) or _bare_sentence(node, line.text):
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
        table = {line.number: line for line in lines}
        for line in lines:
            if message := (_and_of_alternatives(line.node, table)
                           or _and_of_range(line.node, line.text)):
                add(line.number, "warning", message)
        number, node = _result_line(table, len(lines))
        if isinstance(node, ovid.Bool) and node.op == "or" and sum(
                isinstance(p, ovid.Ref) and _combination(table[p.line].node)
                for p in node.parts) >= 2:
            add(number, "warning", ENDS_IN_OR)
    return sorted(findings, key=lambda f: (f["line"], f["level"]))
