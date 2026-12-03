"""Apply Ovid's word rules to records on this computer.

PubMed cannot search word stems near one another, so the translator widens such lines
and returns far more than Ovid would. This reads the candidate records and removes
those that cannot match the strategy. Every condition is judged True, False or unknown
(None); a record is removed only when the whole strategy is False for it. Subject
headings, publication types and other fields not judged here are unknown unless
PubMed has been asked which records match them. Exclusions are left to the query.
"""
import re
import unicodedata

from . import ovid

# The record fields each Ovid label searches. A label not listed cannot be judged.
# Only these labels may remove a record whose words are absent: for the others the fields
# Ovid searches are not known to match ours, so an absence says nothing. ".mp." counts
# only when the word has no digit, because registry numbers are searched by it too.
STRICT = ("ti", "ab")
SOURCES = {"ti": ("ti",), "ab": ("ab",), "tw": ("ti", "ab"), "kf": ("kw",), "kw": ("kw",),
           "ot": ("ot",), "mp": ("ti", "ab", "ot", "kw", "mh", "nm")}
WORD = re.compile(r"[^\W_]+")
PATTERN_WORD = re.compile(r"(?:[^\W_]|[*$?#:])+")
LETTERS = str.maketrans({"\u00e6": "ae", "\u0153": "oe", "\u00f8": "o", "\u0142": "l",
                         "\u0111": "d"})
APOSTROPHE = re.compile("(?<=[^\\W_])['\u2019](?=[^\\W_]|\\s|$)")
HYPHEN = re.compile("(?<=[^\\W_])[-\u2010\u2011](?=[^\\W_])")
DOT = re.compile(r"(?<=[^\W_])\.(?=[^\W_])")
GREEK_NAMES = dict(zip(
    "\u03b1\u03b2\u03b3\u03b4\u03b5\u03b6\u03b7\u03b8\u03b9\u03ba\u03bb\u03bc"
    "\u03bd\u03be\u03bf\u03c0\u03c1\u03c3\u03c4\u03c5\u03c6\u03c7\u03c8\u03c9",
    "alpha beta gamma delta epsilon zeta eta theta iota kappa lambda mu nu xi omicron pi "
    "rho sigma tau upsilon phi chi psi omega".split()))
GREEK = re.compile("[" + "".join(GREEK_NAMES) + "]")


def plain(text):
    """Lower case without accents, as words are compared."""
    text = unicodedata.normalize("NFKD", text)
    text = "".join(c for c in text if not unicodedata.combining(c)).casefold()
    return text.translate(LETTERS)


def readings(text):
    """The word lists a database might index for a text.

    A removed record cannot be recovered, so a word is also read without its
    apostrophe, hyphen or inner full stop, and a Greek letter also by its name.
    """
    text = plain(text)
    named = GREEK.sub(lambda m: f" {GREEK_NAMES[m.group()]} ", text)
    out = {}
    for form in (text, named):
        for joined in (form, *(mark.sub("", form) for mark in (APOSTROPHE, HYPHEN, DOT))):
            out[tuple(WORD.findall(joined))] = None
    return [list(words) for words in out]


def query_readings(text):
    """The spellings of a search text to try: as written, and without an apostrophe, hyphen
    or inner full stop, and with a Greek letter as its name. A record is read the same way
    (see `readings`), so "crohn's" finds "Crohns" and "covid-19" finds "COVID19"."""
    text = plain(text)
    out = {}
    for form in (text, GREEK.sub(lambda m: f" {GREEK_NAMES[m.group()]} ", text)):
        for variant in (form, *(mark.sub("", form) for mark in (APOSTROPHE, HYPHEN, DOT))):
            out[variant] = None
    return list(out)


class _Wild:
    """A search word with wildcards: its literal start (a quick test) and a regular expression."""
    __slots__ = ("prefix", "regex")

    def __init__(self, prefix, regex):
        self.prefix, self.regex = prefix, regex

    def fullmatch(self, word):
        return word.startswith(self.prefix) and self.regex.fullmatch(word) is not None


class Words(list):
    """The words of one field. Where each word occurs, and where each pattern matches, is
    worked out once and kept, because the same few thousand words are asked about by
    every term of a strategy."""

    def __init__(self, words=()):
        super().__init__(words)
        self._where = None
        self._found = {}

    def positions(self, pattern):
        """Sorted positions at which this pattern (a string or a _Wild) matches a word."""
        found = self._found.get(pattern)
        if found is None:
            if self._where is None:
                self._where = {}
                for i, word in enumerate(self):
                    self._where.setdefault(word, []).append(i)
            if isinstance(pattern, str):
                found = self._where.get(pattern, ())
            else:
                found = sorted(i for word, at in self._where.items()
                               if pattern.fullmatch(word) for i in at)
            self._found[pattern] = found
        return found


def _hit(pattern, word):
    return pattern == word if isinstance(pattern, str) else pattern.fullmatch(word)


def _word_pattern(word):
    """The pattern for one search word: the word itself (a string) if it has no wildcard,
    else a _Wild. None if the word says nothing."""
    if not WORD.search(word):
        return None
    out, prefix, wild = [], "", False
    for piece in re.split(r"([*$:]\d*|[?#])", word):
        if not piece:
            continue
        if piece[0] in "*$:":
            limit = piece[1:]
            out.append(r"[^\W_]{0,%d}" % int(limit) if limit else r"[^\W_]*")
            wild = True
        elif piece == "?":
            out.append(r"[^\W_]?")
            wild = True
        elif piece == "#":
            out.append(r"[^\W_]")
            wild = True
        else:
            out.append(re.escape(piece))
            if not wild:
                prefix += piece
    if not wild:
        return prefix
    return _Wild(prefix, re.compile("".join(out)))


class Record:
    """A record's fields as lists of words; each title, keyword or heading on its own."""

    def __init__(self, fields):
        self.fields = {name: [Words(words) for text in texts for words in readings(text)]
                       for name, texts in fields.items()}


# On 3 December 2026 all 21 originals the rules removed from CD011436 were reviews, kept by
# the words "review" or "meta analysis" on a .mp. line: the record text read here has no
# publication type, so such a word proves nothing about absence.
PUBLICATION_TYPE_WORD = re.compile(
    r"review|meta[\s?\-]*analy|trial|case report|guideline|editorial|letter|comment|"
    r"comparative|evaluation stud|validation stud|randomi[sz]ed", re.I)


def strict(node):
    """May a record that lacks these words be judged not to match? See STRICT."""
    if isinstance(node, ovid.Term):
        labels = node.fields or ("mp",)
        # A truncation limit ("exercise*1") is a digit but not a registry number.
        digits = re.search(r"\d", re.sub(r"[*$:]\d*", "", node.text))
        if "mp" in labels and PUBLICATION_TYPE_WORD.search(node.text):
            return False  # Ovid's .mp. also matched the publication type (measured 3 Dec 2026)
        return all(label in STRICT or (label == "mp" and not digits) for label in labels)
    if isinstance(node, (ovid.Adj, ovid.Bool)):
        return all(strict(part) for part in node.parts)
    return False


def sources(node):
    """The record fields a term or adjacency searches, or None if not all are known."""
    if isinstance(node, ovid.Term):
        labels = node.fields or ("mp",)
        if any(label not in SOURCES for label in labels):
            return None
        return tuple(dict.fromkeys(f for label in labels for f in SOURCES[label]))
    if isinstance(node, (ovid.Adj, ovid.Bool)):
        found = [sources(p) for p in node.parts]
        if any(f is None for f in found):
            return None
        return tuple(dict.fromkeys(f for group in found for f in group))
    return None


def _outside(node):
    """Is this a condition that only PubMed can judge?"""
    if isinstance(node, (ovid.Ref, ovid.Bool, ovid.Not, ovid.UnsupportedLimit, ovid.Dates)):
        return False
    return not isinstance(node, (ovid.Term, ovid.Adj)) or sources(node) is None


def _parts(node):
    """The parts of an OR or AND, with an OR's outside conditions gathered into one."""
    if node.op != "or":
        return node.parts
    outside = tuple(p for p in node.parts if _outside(p))
    if len(outside) < 2 or len(outside) == len(node.parts):
        return node.parts  # all outside: gathering them again would never end
    return tuple(p for p in node.parts if not _outside(p)) + (ovid.Bool("or", outside),)


def _together(node):
    return isinstance(node, ovid.Bool) and node.op == "or" and all(map(_outside, node.parts))


def lookups(lines, final=None):
    """The conditions to ask PubMed about, in the order the strategy reaches them."""
    table = {line.number: line for line in lines}
    out, seen = {}, set()

    def walk(node):
        if _outside(node) or _together(node):
            out[node] = None
        elif isinstance(node, ovid.Ref):
            if node.line not in seen:
                seen.add(node.line)
                walk(table[node.line].node)
        elif isinstance(node, ovid.Bool):
            for part in _parts(node):
                walk(part)
        elif isinstance(node, ovid.Not):
            walk(node.keep)
        elif isinstance(node, ovid.UnsupportedLimit):
            walk(node.child)

    walk(ovid.Ref(final or len(lines)))
    return list(out)


class Judge:
    def __init__(self, lines, answers=None, asked=()):
        self.lines = {line.number: line for line in lines}
        self.answers = answers or {}  # condition: the records PubMed says match it
        self.asked = asked  # the records those answers cover
        self.pmid = None
        self._patterns = {}

    def patterns(self, text):
        """The word patterns of each spelling of a search text, or None if none can be read."""
        if text not in self._patterns:
            variants = []
            for variant in query_readings(text):
                found = [_word_pattern(w) for w in PATTERN_WORD.findall(variant)]
                if found and None not in found and found not in variants:
                    variants.append(found)
            self._patterns[text] = variants or None
        return self._patterns[text]

    def line(self, number, record, seen):
        """Value of a line. Earlier lines it needs are worked out first, in order, so a long
        chain of lines referring to lines never nests deeper than one line."""
        if number in seen:
            return seen[number]
        needed, todo = set(), [number]
        while todo:
            n = todo.pop()
            if n in needed or n in seen:
                continue
            needed.add(n)
            target = self.lines[n]
            if target.error:
                raise ValueError(f"line {n}: {target.error}")
            todo += [r.line for r in ovid._walk(target.node) if isinstance(r, ovid.Ref)]
        for n in sorted(needed):
            seen[n] = self.node(self.lines[n].node, record, seen)
        return seen[number]

    def node(self, node, record, seen):
        if node in self.answers and self.pmid in self.asked:
            return self.pmid in self.answers[node]
        if isinstance(node, ovid.Ref):
            return self.line(node.line, record, seen)
        if isinstance(node, ovid.Bool):
            values = [self.node(p, record, seen) for p in _parts(node)]
            decides = node.op == "or"  # True settles OR, False settles AND
            if any(v is decides for v in values):
                return decides
            return None if any(v is None for v in values) else not decides
        if isinstance(node, ovid.Not):
            return self.node(node.keep, record, seen)
        if isinstance(node, ovid.UnsupportedLimit):
            return self.node(node.child, record, seen)
        if isinstance(node, (ovid.Term, ovid.Adj)):
            names = sources(node)
            if names is None:
                return None
            unknown = False
            for name in names:
                for words in record.fields.get(name, ()):
                    spans = self.spans(node, words)
                    if spans is None:
                        unknown = True
                    elif spans:
                        return True
            return None if unknown or not strict(node) else False
        return None  # headings, dates and anything new: not judged

    def spans(self, node, words):
        """Where node occurs in one field, as (first, last) word positions; None if unclear."""
        if isinstance(node, ovid.Term):
            variants = self.patterns(node.text)
            if variants is None:
                return None
            found = []
            for wanted in variants:
                size = len(wanted)
                for i in words.positions(wanted[0]):
                    if i + size <= len(words) and all(
                            _hit(p, words[i + j]) for j, p in enumerate(wanted) if j):
                        found.append((i, i + size - 1))
            return found
        if isinstance(node, ovid.Bool) and node.op == "or":
            found = [self.spans(p, words) for p in node.parts]
            if any(f is None for f in found):
                return None
            return [span for group in found for span in group]
        if isinstance(node, ovid.Adj):
            previous = self.spans(node.parts[0], words)
            first = previous
            for part in node.parts[1:]:
                here = self.spans(part, words)
                if previous is None or here is None:
                    return None
                joined = [((min(a[0], b[0]), max(a[1], b[1])), b)
                          for a in previous for b in here
                          if max(b[0] - a[1], a[0] - b[1]) <= node.distance]
                previous = [b for _, b in joined]
                first = [whole for whole, _ in joined]
            return first
        return None


def matches(lines, fields, final=None, judge=None):
    """True, False or None (cannot tell): does this record match the strategy?"""
    judge = judge or Judge(lines)
    return judge.line(final or len(lines), Record(fields), {})


def split(lines, pmids, records, final=None, answers=None, asked=()):
    """(kept, removed). A record without text to judge is kept."""
    judge = Judge(lines, answers, asked)
    kept, removed = [], []
    for pmid in pmids:
        judge.pmid = pmid
        no = pmid in records and matches(lines, records[pmid], final, judge) is False
        (removed if no else kept).append(pmid)
    return kept, removed
