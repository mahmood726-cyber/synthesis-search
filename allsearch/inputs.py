"""Read what a person types or saves: a strategy and a list of PMIDs."""
import re

from . import ovid

# A bullet copied from a document in front of a line.
BULLET = re.compile(r"^(?:[\u2022\u25aa\u25e6\u2023\u00b7\u25cf-]|>+)\s+")  # or an email quote
# A result count at the end of a line: "(1,234)", or digits after a space or tab.
COUNT = re.compile(r"\s\(?(?:\d{1,3}(?:,\d{3})+|\d+)\)?$")
# The form journals print. On every line it can only be a count, so it is removed.
PRINTED_COUNT = re.compile(r"\s+\(\s*(?:\d{1,3}(?:,\d{3})+|\d+)\s*\)$")
# Ovid's results table copied whole: number, tab, line, tab, count.
TABBED_ROW = re.compile(r"#?\d+[.)]?\t.+\t\s*(?:\d{1,3}(?:,\d{3})+|\d+)")
TABBED_COUNT = re.compile(r"\t\s*(?:\d{1,3}(?:,\d{3})+|\d+)$")

# Ovid's results table may carry a "Type" column after the count.
TYPE_COLUMN = re.compile(r"(?P<row>#?\d+[.)]?\t.+\t\s*(?:\d{1,3}(?:,\d{3})+|\d+))"
                         r"\t\s*(?:Advanced|Basic)", re.I)
# What Ovid prints above a saved or copied search history.
STRATEGY_TITLE = re.compile(r"search\s+strategy\s*:?", re.I)
RULE = re.compile(r"-{5,}")
HEADER = re.compile(
    r"database\s*:.*|search\s+strategy\s*:?|-{5,}|ovid\s+medline\b.*|medline\b.*<.*>"
    r"|#\s+searches\s+results(?:\s+(?:type|actions|annotations))*", re.I)

# A typed line number: "1 text", "1. text", "1) text", "1: text", "#1 text".
NUMBER = re.compile(r"(?P<hash>#)?(?P<n>\d{1,4})(?P<mark>[.):]\s+|\s+)(?P<rest>\S.*)")
# "1.exp Asthma/" or "3.1 or 2". Digits after the dot are otherwise a decimal.
TIGHT = re.compile(r"(?P<n>\d{1,4})[.)]"
                   r"(?P<rest>[A-Za-z(*\"'].*|\d+(?:\s+(?:and|or|not)\s+\d+)+)", re.I)
NOTE_LINE = re.compile(r"\[.*\]")  # an author's note on a line of its own
# "1 or 2" joins two lines; it is not line 1 holding "or 2".
JOINS = re.compile(r"(?:and|or|not|adj\d*)\s+#?\d+(?![\d-])", re.I)


def _numbered(line, position):
    """(number, rest, marked) if the line starts with what may be its number, else None."""
    match = NUMBER.fullmatch(line)
    if match:
        plain = match["mark"].isspace() and "\t" not in match["mark"]
        if match["mark"].isspace() and JOINS.match(match["rest"]):
            return None
        return int(match["n"]), match["rest"], bool(match["hash"]) or not plain
    match = TIGHT.fullmatch(line)
    if match and int(match["n"]) == position:
        return position, match["rest"], False
    return None


def _all_lines(text):
    lines = [BULLET.sub("", ovid.normalise(line).strip()).strip() for line in text.splitlines()]
    return [line for line in lines if line]


def _without_header(lines):
    """Drop Ovid's header, only when what follows is numbered 1, 2, 3.

    The numbers show that no search line went with the header.
    """
    start = 0
    for i in range(1, len(lines)):
        if RULE.fullmatch(lines[i]) and STRATEGY_TITLE.fullmatch(lines[i - 1]):
            start = i + 1  # a wrapped database name sits above this
    while start < len(lines) and HEADER.fullmatch(lines[start]):
        start += 1
    rest = [line for line in lines[start:] if not NOTE_LINE.fullmatch(line)]
    found = [_numbered(line, n) for n, line in enumerate(rest, 1)]
    fits = rest and all(f is not None and f[0] == n for n, f in enumerate(found, 1))
    return lines[start:] if start and fits else lines


def _typed(text):
    lines = _without_header(_all_lines(text))
    typed_rows = [TYPE_COLUMN.fullmatch(line) for line in lines]
    if len(lines) > 1 and all(typed_rows):
        return [match["row"] for match in typed_rows]
    return lines


def headers_removed(text):
    """How many header lines strategy_lines takes off the top."""
    return len(_all_lines(text)) - len(_typed(text))


def _count_form(lines):
    """The pattern of the counts on every line, or None if these are not all counts."""
    if len(lines) < 2:
        return None
    if all(PRINTED_COUNT.search(line) for line in lines):
        return PRINTED_COUNT
    if all(TABBED_ROW.fullmatch(line) for line in lines):
        return TABBED_COUNT
    return None


def counts_removed(text):
    """How many lines had a result count that strategy_lines takes off."""
    lines = _typed(text)
    return len(lines) if _count_form(lines) else 0


def _without_notes(lines):
    """Drop unnumbered note lines from a strategy whose other lines all carry numbers."""
    rest = [line for line in lines if not NOTE_LINE.fullmatch(line)]
    numbered = rest and all(_numbered(line, n) for n, line in enumerate(rest, 1))
    return rest if numbered else lines


def notes_removed(text):
    """How many note lines strategy_lines takes out of a numbered strategy."""
    lines = _typed(text)
    return len(lines) - len(_without_notes(lines))


def strategy_lines(text):
    """One strategy line per text line, with typed line numbers checked and removed.

    Strategies refer to lines by number, so numbers are removed only when every line
    carries its own position. Anything that looks numbered but does not fit is refused:
    guessing would combine the wrong lines.
    """
    lines = _typed(text)
    if not lines:
        raise ValueError("the strategy is empty")
    lines = _without_notes(lines)
    if form := _count_form(_typed(text)):
        lines = [form.sub("", line) for line in lines]
    if len(lines) > 1 and all(COUNT.search(line) for line in lines):
        raise ValueError(
            "every line ends with a number: these look like Ovid's result counts. Remove "
            "the number at the end of each line.")
    found = [_numbered(line, position) for position, line in enumerate(lines, 1)]
    fits = [f is not None and f[0] == position for position, f in enumerate(found, 1)]
    if all(fits):
        return [f[1].strip() for f in found]
    present = [f for f in found if f is not None]
    meant = any(f[2] for f in present) or (len(present) > 1 and 2 * len(present) > len(lines))
    if not meant:
        return lines
    position = fits.index(False) + 1
    line, number = lines[position - 1], found[position - 1]
    what = ("has no line number although other lines do" if number is None
            else f"is numbered {number[0]}")
    raise ValueError(
        f"line numbers do not fit: text line {position} ({line[:40]!r}) {what}. Number every "
        "line 1, 2, 3 with nothing missing, or remove all the numbers. A heading, or a line "
        "wrapped onto two, causes this.")


PUBMED_LINK = re.compile(
    r"https?://(?:pubmed\.ncbi\.nlm\.nih\.gov|(?:www\.)?ncbi\.nlm\.nih\.gov/pubmed)/"
    r"([0-9]{1,9})/?(?:\?[^\s,;]*)?(?![^\s,;])", re.I)


def pmids(text, where="the PMID list"):
    """PMIDs, written as numbers, 'PMID: 123' or PubMed links. Anything else is an error.

    Several may share a row, separated by spaces, commas or semicolons. They must then have
    five digits or more, so that "21,835,638" is not read as three studies.
    """
    out = []
    for number, raw in enumerate(text.splitlines(), 1):
        value = PUBMED_LINK.sub(r"\1", raw)
        value = re.sub(r"PMID\s*:?\s*", " ", value, flags=re.I)
        found = [part for part in re.split(r"[\s,;]+", value) if part]
        shortest = 5 if len(found) > 1 else 1
        if not all(re.fullmatch(r"\d{%d,9}" % shortest, part) for part in found):
            raise ValueError(f"{where}, row {number}: not a PMID: {raw.strip()[:60]!r}")
        out.extend(found)
    return out
