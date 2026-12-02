"""Search words for the live registers, written the way people write them in PubMed.

One box can hold plain words (all must appear), "quoted phrases", and OR between
alternatives: `sacubitril "heart failure" OR entresto`. The same words are sent to every
live register, each in its own syntax; an OR is run as separate searches whose trials are
joined, so no register has to understand it. Brackets and NOT are refused with a message
rather than turned into something else.
"""
import itertools
import re

MAX_ALTERNATIVES = 5
MAX_TOKENS = 12
MAX_CHARS = 300
TOKEN = re.compile(r'"([^"]*)"|(\S+)')


def parse(text, phrase=False):
    """[[(text, is_phrase), ...], ...]: alternatives, each a list of terms that must all
    appear. phrase=True keeps a box without quotes or OR together as one phrase."""
    text = " ".join((text or "").replace("“", '"').replace("”", '"').split())
    if not text:
        return []
    if len(text) > MAX_CHARS:
        raise ValueError(f"a box can hold at most {MAX_CHARS} characters for the registers")
    if "(" in text or ")" in text:
        raise ValueError("brackets are not read by the registers here: write alternatives as "
                         "A OR B")
    if text.count('"') % 2:
        raise ValueError('a quotation mark is not closed: write "like this"')
    if '"' not in text and not re.search(r"(?<!\S)OR(?!\S)", text) and phrase:
        words = re.sub(r"[,;]", " ", text).split()
        return [[(" ".join(words), True)]] if words else []
    alternatives, current = [], []
    for match in TOKEN.finditer(text):
        quoted, bare = match.group(1), match.group(2)
        if quoted is not None:
            words = " ".join(quoted.split())
            if words:
                current.append((words, True))
            continue
        bare = bare.strip(",;")
        if bare == "OR":
            if not current:
                raise ValueError("OR needs words on both sides")
            alternatives.append(current)
            current = []
        elif bare in ("AND", ""):
            continue
        elif bare == "NOT":
            raise ValueError("NOT is not read by the registers here: remove it and look through "
                             "the results")
        else:
            current.append((bare, False))
    if not current:
        raise ValueError("OR needs words on both sides")
    alternatives.append(current)
    if any(len(a) > MAX_TOKENS for a in alternatives):
        raise ValueError(f"use at most {MAX_TOKENS} words or phrases between ORs")
    return alternatives


def expand(condition="", intervention="", other=""):
    """The searches to run: [{"condition": [terms], "rest": [terms]}]. The condition and
    intervention boxes keep plain words together as a phrase; the other box takes them as
    separate words. Alternatives in any box multiply, up to a limit."""
    boxes = [parse(condition, phrase=True) or [[]], parse(intervention, phrase=True) or [[]],
             parse(other) or [[]]]
    out = []
    for c, i, o in itertools.product(*boxes):
        if c or i or o:
            out.append({"condition": c, "rest": i + o})
    if len(out) > MAX_ALTERNATIVES:
        raise ValueError(f"these words make {len(out)} searches; at most {MAX_ALTERNATIVES} "
                         "are run: use fewer ORs")
    return out


def quoted(terms):
    """Terms as a registry reads them: a phrase of several words in quotes."""
    return [f'"{t}"' if is_phrase and " " in t else t for t, is_phrase in terms]


def anded(alternative):
    """All terms of one search joined by AND."""
    return " AND ".join(quoted(alternative["condition"] + alternative["rest"]))


def combine(replies):
    """One reply from the replies of several searches: trials joined (the first copy of a
    number kept); the total is the joined count plus whatever each search left untaken,
    so it is never below what was taken and equals it only when nothing was left."""
    if len(replies) == 1:
        return replies[0]
    seen = {}
    for reply in replies:
        for trial in reply["trials"]:
            seen.setdefault(trial["id"], trial)
    left = sum(max(0, r["total"] - len(r["trials"])) for r in replies)
    return {"trials": list(seen.values()), "total": len(seen) + left,
            "sent": {"searches": [r["sent"] for r in replies]},
            "data_timestamp": max(r["data_timestamp"] for r in replies)}
