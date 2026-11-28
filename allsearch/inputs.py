"""Read what a person types or saves: a strategy and a list of PMIDs."""
import re


def strategy_lines(text):
    """One strategy line per text line. Leading numbers like '1.' or '1)' are removed."""
    lines = []
    for raw in text.splitlines():
        line = re.sub(r"^\s*#?\d+[.)\t]\s*", "", raw).strip()
        if line:
            lines.append(line)
    if not lines:
        raise ValueError("the strategy is empty")
    return lines


def pmids(text, where="the PMID list"):
    """One PMID per line, optionally written 'PMID: 123'. Anything else is an error."""
    out = []
    for number, raw in enumerate(text.splitlines(), 1):
        value = re.sub(r"^\s*PMID\s*:?\s*", "", raw, flags=re.I).strip().rstrip(",;")
        if not value:
            continue
        if not re.fullmatch(r"\d{1,9}", value):
            raise ValueError(f"{where}, row {number}: not a PMID: {raw.strip()[:60]!r}")
        out.append(value)
    return out
