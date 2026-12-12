"""Parse Ovid MEDLINE style search strategies into a query tree.

Anything the parser does not understand raises StrategyError for that line. It
never guesses: a silently misread line would corrupt every count that follows.
"""
import re
import unicodedata
from dataclasses import dataclass, field

FIELDS = "ti|ab|tw|mp|pt|fs|xs|sh|af|kw|kf|ed|rn|ot|hw|nm|au|yr|dp|dt|dc|ep|ez"
SUFFIX = rf"\.(?i:{FIELDS})(?:,\s*(?i:{FIELDS})(?![A-Za-z]))*,?\.?(?=\s|\)|\(|$)"
# Looks like a field label but was not read as one.
UNREAD_LABEL = re.compile(r"\.[a-z]{2}(?:,\s*[a-z]{2})*[.,]?$", re.I)
# A field label stuck to other text: typing or copying damage.
GLUED = re.compile(
    rf"\.(?:{FIELDS})(?:,[a-z]{{2,5}})*[.,]|\.[a-z]{{2}}(?:,[a-z]{{2,5}})+[.,]*$"
    r"|\.[a-z]{2}\.[.,]+$", re.I)
# Typing and copying put these where Ovid has plain quotes and hyphens.
PLAIN = str.maketrans({
    "\u201c": '"', "\u201d": '"', "\u2018": "'", "\u2019": "'", "\u2010": "-",
    "\u2011": "-", "\u2012": "-", "\u2013": "-", "\u2014": "-", "\u2212": "-",
    "\u2217": "*",  # typesetting prints Ovid's truncation mark this way
    # Turkish dotted and dotless i: Python and JavaScript disagree on whether these are
    # the letter i, so a damaged field label was refused by one and searched by the other.
    "\u0130": "I", "\u0131": "i"})
# A field label that is no Ovid label ("asthma.tiab.") was searched as a word.
MISTYPED = re.compile(r"\.[a-z]{2,10}(?:[,&][a-z]{2,10})+\.?$|\.[a-z]{2,10}\.$"
                      r"|\.(?:tiab|title|abstract|abs|mesh)$", re.I)
PUBMED_TAG = re.compile(r"\[(?:tiab|ti|mh|mesh|majr|pt|tw|all|au|dp|sh|nm|ot|pa|la)\b", re.I)
# EBSCO and Cochrane Library forms, in capitals as those services print them.
OTHER_DATABASE = re.compile(
    r"(?:^|[\s(])(?:TI|AB|MH|SU|TX|TS)\s+[\w\"(]|\s(?:NEAR|NEXT)(?:/\d+)?\s")
# "AND#" or "or*": an operator with a stray mark was searched as a word.
DAMAGED_OPERATOR = re.compile(r"(?:and|or|not)[#?*$:]+", re.I)
QUESTION = re.compile(r"(?:is|are|does|do|can|could|should|would|how|what|which|why|has|have)"
                      r"(?:\s+\S+){3,}", re.I)
# Ovid's own note of what .mp. covers, copied along with the line.
MP_NOTE = re.compile(r"\s*\[mp=[^\[\]]*\]", re.I)
PAGE_LINE = re.compile(r"page\s+\d+(?:\s+of\s+\d+)?", re.I)
TOKEN = re.compile(
    rf"""\s*(?:
    (?P<suffix>{SUFFIX}) |
    (?P<quoted>"[^"]*") |
    (?P<slash>/(?:(?!(?i:or)(?![A-Za-z]))(?P<sub>(?i:[a-z]{{2}}(?:,\s*(?!(?:or|and)\b)[a-z]{{2}}(?![a-z]))*))(?![A-Za-z]))?(?:\s*\[[^\]]*\])?) |
    (?P<open>\() | (?P<close>\)) |
    (?P<word>(?:(?!{SUFFIX})[^\s()"/])+)
    )""", re.X)
BOOLEAN = ("and", "or", "not")
ADJ = re.compile(r"adj(\d*)$", re.I)


# A line that only joins earlier lines, followed by the author's note in brackets.
ANNOTATED = re.compile(
    r"((?:or|and)\s*/\s*[\d,\-\s#]*\d|#?\d+(?:\s+(?:and|or|not)\s+#?\d+)*)\s*\[[^\[\]]*\]",
    re.I)
# Duplicate removal changes nothing in PubMed, which lists each record once.
DEDUPLICATE = re.compile(r"remove\s+duplicates\s+from\s+#?(\d+)", re.I)
# Other Ovid commands. Searched as words, one of these silently emptied a search.
COMMAND = re.compile(
    r"(?:remove|limit|sort|rank|purge|keep|from)\s[^./]*\d[^./]*"
    r"|\.\.[a-z].*|dedup\b[^./]*|use\s+[a-z]{3,6}", re.I)


# A pasted title above a strategy would shift every line reference.
HEADING_LINE = re.compile(
    r"(?:ovid\b[^./]*|medline\s+(?:ovid|all|and|in-process|<)[^./]*|database\s*:.*"
    r"|(?:medline(?:\s*\(ovid\))?\s+)?search\s+strategy\b[^./]*)", re.I)


# A whole line that may be one heading whose name holds "and" or "or".
SPLIT_HEADING = re.compile(
    r"(?P<before>(?:exp\s+)?\*?)\s*(?P<name>[^\"()./*]+?)\s*"
    r"(?P<after>/(?:\s*[a-z]{2}(?:\s*,\s*[a-z]{2})*)?)", re.I)


SLASH_IN_TEXT = ("a '/' here is read as the end of a subject heading, inside text: if it is "
                 "part of a word, put that word in quotation marks")


NOT_A_LINE_NUMBER = ("so a number in it is not read as a line number: check for a missing "
                     "'and' or 'or'")


class StrategyError(ValueError):
    pass


def _quoting_advice(line):
    """How to write the line if it names one heading, or "" if it does not look so.

    Advice only: whether the name is a heading is for the searcher to say.
    """
    match = SPLIT_HEADING.fullmatch(line)
    if not match:
        return ""
    name = match.group("name")
    parts = re.split(r"\b(?:and|or)\b", name, flags=re.I)
    if len(parts) < 2 or any(re.fullmatch(r"\s*(?:#?\d+)?\s*", p) for p in parts):
        return ""
    if re.search(r"\bexp\b", name, re.I):
        return ""
    return ('a heading containing "and" or "or" must be in quotation marks. If this line '
            f'names one heading, write: {match.group("before")}"{name}"{match.group("after")}')


def normalise(text):
    """Undo what copying does to characters; invisible ones are removed.

    Tabs are kept, because they can separate a line number from its line.
    """
    text = unicodedata.normalize("NFKC", text).translate(PLAIN)
    return "".join(c for c in text if unicodedata.category(c) != "Cf")


@dataclass(frozen=True)
class Term:
    text: str
    fields: tuple = ()


@dataclass(frozen=True)
class Heading:
    name: str
    explode: bool = False
    major: bool = False
    subheadings: tuple = ()


@dataclass(frozen=True)
class Ref:
    line: int


@dataclass(frozen=True)
class Bool:
    op: str  # "and" | "or"
    parts: tuple


@dataclass(frozen=True)
class Not:
    keep: object
    drop: object


@dataclass(frozen=True)
class Adj:
    distance: int
    parts: tuple


@dataclass(frozen=True)
class Dates:
    field: str  # "ed" or "yr"
    start: str  # YYYY/MM/DD
    end: str


@dataclass(frozen=True)
class UnsupportedLimit:
    child: object
    text: str


@dataclass
class Line:
    number: int
    text: str
    node: object = None
    error: str = ""
    notes: list = field(default_factory=list)


def _tokens(text):
    position, out = 0, []
    text = text.rstrip()
    while position < len(text):
        match = TOKEN.match(text, position)
        if not match or match.end() == position:
            raise StrategyError(f"cannot read from: {text[position:position + 30]!r}")
        kind = match.lastgroup if match.lastgroup != "sub" else "slash"
        value = match.group(kind)
        extra = match.group("sub") if kind == "slash" else None
        out.append((kind, value, extra))
        position = match.end()
    return out


def _operator(token):
    if token is None or token[0] != "word":
        return None
    word = token[1].lower()
    if word in BOOLEAN:
        return word
    return "adj" if ADJ.match(word) else None


class _Parser:
    def __init__(self, tokens, number):
        self.tokens, self.i, self.number = tokens, 0, number
        self.numbered = set()  # unquoted phrases holding a bare number

    def peek(self):
        return self.tokens[self.i] if self.i < len(self.tokens) else None

    def take(self):
        token = self.peek()
        self.i += 1
        return token

    def expression(self):
        parts, operators = [self.adjacency()], []
        while _operator(self.peek()) in BOOLEAN:
            operators.append(_operator(self.take()))
            parts.append(self.adjacency())
        if not operators:
            return parts[0]
        if "or" in operators and set(operators) != {"or"}:
            raise StrategyError("mixes OR with AND/NOT without brackets: order is ambiguous")
        if set(operators) == {"or"}:
            return Bool("or", tuple(parts))
        node = parts[0]
        for op, part in zip(operators, parts[1:]):
            if op == "not":
                node = Not(node, part)
            elif isinstance(node, Bool) and node.op == "and":
                node = Bool("and", node.parts + (part,))
            else:
                node = Bool("and", (node, part))
        return node

    def adjacency(self):
        parts, distance = [self.operand()], 0
        while _operator(self.peek()) == "adj":
            size = ADJ.match(self.take()[1]).group(1)
            if size and int(size) == 0:
                raise StrategyError("adj0 has no meaning here: use adj1 for neighbouring words")
            distance = max(distance, int(size or 1))
            parts.append(self.operand())
        if len(parts) == 1:
            return parts[0]
        node = Adj(distance, tuple(parts))
        last = parts[-1]
        if isinstance(last, Term) and last.fields and all(
                not getattr(p, "fields", ()) for p in parts[:-1]):
            node = _apply_fields(node, last.fields)
        return node

    def operand(self):
        token = self.peek()
        if token is None:
            raise StrategyError("line ends where a term was expected")
        if token[0] == "open":
            self.take()
            node = self.expression()
            closing = self.take()
            if closing is None or closing[0] != "close":
                if any(isinstance(n, Heading) for n in _walk(node)):
                    raise StrategyError(SLASH_IN_TEXT)
                raise StrategyError("bracket is not closed")
            return self.suffixed(node)
        words, quoted = [], False
        while (token := self.peek()) and token[0] in ("word", "quoted") and not _operator(token):
            quoted |= token[0] == "quoted"
            if token[0] == "word" and DAMAGED_OPERATOR.fullmatch(token[1]):
                raise StrategyError(f"operator not understood: {token[1]!r}")
            if token[0] == "word" and PUBMED_TAG.search(token[1]):
                raise StrategyError(
                    f"this looks like PubMed syntax, which is not read here ({token[1]!r}): "
                    "paste the Ovid MEDLINE strategy")
            if token[0] == "word" and ("[" in token[1] or "]" in token[1]):
                raise StrategyError(f"square brackets not understood: {token[1]!r}")
            if token[0] == "word" and (UNREAD_LABEL.search(token[1])
                                       or GLUED.search(token[1])
                                       or MISTYPED.search(token[1])):
                raise StrategyError(f"field label not understood: {token[1]!r}")
            if token[0] == "quoted" and (token[1][1:-1] != token[1][1:-1].strip() or not token[1][1:-1].strip()):
                raise StrategyError(
                    f"quotation marks around spaces or an operator: {token[1]!r}. A stray quotation mark "
                    "can turn 'or' into part of a phrase")
            words.append(token[1].strip('"').strip() if token[0] == "quoted" else token[1])
            self.take()
        if not words:
            if token and token[0] == "suffix":
                raise StrategyError(
                    f"a field label {token[1].strip()!r} has no word before it: write the "
                    "words first, as in asthma" + token[1].strip())
            raise StrategyError(f"expected a term, found {token[1] if token else 'nothing'!r}")
        if self.peek() and self.peek()[0] == "slash":
            return self.heading(words, self.take()[2])
        if len(words) > 1 and words[0].lower() == "limit" and re.fullmatch(r"#?\d+", words[1]):
            raise StrategyError("'limit' must be on a line of its own")
        if words[0].lower() == "exp":
            raise StrategyError("'exp' used without a subject heading '/'")
        if len(words) == 1 and not quoted and re.fullmatch(r"#?\d+", words[0]):
            if not (self.peek() and self.peek()[0] == "suffix"):
                reference = int(words[0].lstrip("#"))
                if not 1 <= reference < self.number:
                    year = (' If it is a year, use a line such as limit 1 to yr="2020 - 2022".'
                            if 1800 <= reference <= 2100 else "")
                    raise StrategyError(
                        f"refers to line {reference}, which is not an earlier line.{year}")
                return Ref(reference)
        text = " ".join(w for w in words if w)
        if not text:
            raise StrategyError("empty term")
        if not quoted and len(words) > 1 and any(re.fullmatch(r"#?\d+", w) for w in words):
            self.numbered.add(text)
        return self.suffixed(Term(text))

    def heading(self, words, subheadings):
        explode = words[0].lower() == "exp"
        if explode:
            words = words[1:]
        name = " ".join(words)
        major = name.startswith("*")
        name = name.lstrip("*").strip()
        if not name:
            raise StrategyError("subject heading has no name")
        codes = tuple(s.strip().lower() for s in subheadings.split(",")) if subheadings else ()
        return Heading(name, explode, major, codes)

    def suffixed(self, node):
        token = self.peek()
        if not token or token[0] != "suffix":
            return node
        self.take()
        names = tuple(n.strip().lower() for n in token[1].strip(".,").split(",")
                      if n.strip(" .,"))
        return _apply_fields(node, tuple(n.strip(".") for n in names))


def _apply_fields(node, fields):
    """Give a field list to every term inside node that has none of its own."""
    if isinstance(node, Term):
        return node if node.fields else Term(node.text, fields)
    if isinstance(node, Bool):
        return Bool(node.op, tuple(_apply_fields(p, fields) for p in node.parts))
    if isinstance(node, Adj):
        return Adj(node.distance, tuple(_apply_fields(p, fields) for p in node.parts))
    if isinstance(node, Not):
        return Not(_apply_fields(node.keep, fields), _apply_fields(node.drop, fields))
    if isinstance(node, Heading):
        raise StrategyError(SLASH_IN_TEXT)
    raise StrategyError("a field label cannot be applied to line numbers")


def _walk(node):
    yield node
    for child in getattr(node, "parts", ()):
        yield from _walk(child)
    for name in ("keep", "drop", "child"):
        if hasattr(node, name):
            yield from _walk(getattr(node, name))


def _limit(match, number):
    target, spec = int(match.group(1)), match.group(2).strip()
    if not 1 <= target < number:
        raise StrategyError(f"limits line {target}, which is not an earlier line")
    entry = re.fullmatch(r'ed\s*=\s*"?\s*(\d{8})\s*-\s*(\d{8})\s*"?', spec, re.I)
    year = re.fullmatch(r'yr\s*=\s*"?\s*(\d{4})\s*-\s*(\d{4}|current)\s*"?', spec, re.I)
    if entry:
        start, end = (f"{d[:4]}/{d[4:6]}/{d[6:]}" for d in entry.groups())
        if not all(1000 <= int(d[:4]) <= 3000 and 1 <= int(d[5:7]) <= 12 and 1 <= int(d[8:]) <= 31
                   for d in (start, end)) or start > end:
            raise StrategyError(f"the date limit {spec!r} is not a possible date range")
        return Bool("and", (Ref(target), Dates("ed", start, end)))
    if year:
        end = "3000" if year.group(2).lower() == "current" else year.group(2)
        if not 1000 <= int(year.group(1)) <= int(end) <= 3000:
            raise StrategyError(f"the year limit {spec!r} is not a possible range")
        return Bool("and", (Ref(target), Dates("yr", f"{year.group(1)}/01/01", f"{end}/12/31")))
    named = [part.strip().lower() for part in re.split(r"\s+and\s+", spec.strip("(). "), flags=re.I)]
    if named and all(part in ("english language", "humans") for part in named):
        wanted = [Term("english", ("la",)) if part == "english language"
                  else Term("humans", ("sh",)) for part in dict.fromkeys(named)]
        return Bool("and", (Ref(target), *wanted))
    return UnsupportedLimit(Ref(target), spec)


def _combine(match, number):
    op, spec = match.group(1).lower(), match.group(2)
    refs = []
    for chunk in spec.split(","):
        bounds = [b.strip().lstrip("#") for b in chunk.split("-")]
        if len(bounds) > 2 or not all(b.isdecimal() for b in bounds):
            raise StrategyError(f"cannot read line range {chunk.strip()!r}")
        first, last = int(bounds[0]), int(bounds[-1])
        if not 1 <= first <= last < number:
            raise StrategyError(
                f"range {chunk.strip()} refers to lines that are not earlier lines")
        refs.extend(range(first, last + 1))
    return Bool(op, tuple(Ref(r) for r in refs))


def _unpaired(text):
    """Is any bracket outside quotation marks without its partner?"""
    depth = 0
    for char in re.sub(r'"[^"]*"', "", text):
        depth += {"(": 1, ")": -1}.get(char, 0)
        if depth < 0:
            return True
    return depth != 0


MAX_LINE = 10_000  # characters; the longest saved strategy line has about 2,000
MAX_DEPTH = 60  # brackets inside brackets


def _depth(text):
    depth = deepest = 0
    for char in text:
        depth += {"(": 1, ")": -1}.get(char, 0)
        deepest = max(deepest, depth)
    return deepest


def parse_line(text, number):
    line = Line(number, text)
    if len(text) > MAX_LINE or _depth(text) > MAX_DEPTH:
        line.error = "the line is too long or its brackets are nested too deeply"
        return line
    stripped = " ".join(normalise(text).split()).rstrip(";").strip()
    if MP_NOTE.search(stripped):
        stripped = MP_NOTE.sub("", stripped).strip()
        line.notes.append("Ovid's [mp=...] explanation ignored")
    stripped = re.sub(r"(?<=[\d\")])\.$", "", stripped)  # "1 and 2." joins lines 1 and 2
    if match := ANNOTATED.fullmatch(stripped):
        stripped = match.group(1).strip()
        line.notes.append("bracketed note ignored")
    try:
        if match := re.fullmatch(r"limit\s+#?(\d+)\s+to\s+(.+)", stripped, re.I):
            line.node = _limit(match, number)
        elif match := re.fullmatch(r"(or|and)\s*/\s*([\d,\-\s#]+)", stripped, re.I):
            line.node = _combine(match, number)
        elif match := re.fullmatch(r"(or|and)\s+(\d+\s*-\s*\d+)", stripped, re.I):
            line.node = _combine(match, number)
            line.notes.append("non-standard range syntax read as a line range")
        elif match := DEDUPLICATE.fullmatch(stripped):
            target = int(match.group(1))
            if not 1 <= target < number:
                raise StrategyError(f"refers to line {target}, which is not an earlier line")
            line.node = Ref(target)
            line.notes.append("removal of duplicates not needed: PubMed lists a record once")
        elif HEADING_LINE.fullmatch(stripped):
            raise StrategyError(
                "this looks like a heading, not a search line: remove it, because it "
                "would change which lines the numbers refer to")
        elif PAGE_LINE.fullmatch(stripped) or (
                re.fullmatch(r"#?\d+", stripped) and not line.notes):
            raise StrategyError(
                "this looks like a page number, not a search line: remove it, because "
                "it would change which lines the numbers refer to")
        elif stripped.startswith(("|", ">")):
            raise StrategyError(
                "starts with a mark left over from copying (a table or a quoted email): remove it")
        elif _unpaired(stripped):
            raise StrategyError(
                "a bracket has no partner: the line may be cut short or wrapped onto two")
        elif stripped.count('"') % 2:
            raise StrategyError(
                "a quotation mark has no partner: the line may be cut short or a phrase left open")
        elif stripped.endswith("?") and len(stripped.split()) >= 4:
            raise StrategyError("this looks like a question, not an Ovid search line")
        elif not re.search(SUFFIX, stripped) and OTHER_DATABASE.search(stripped):
            raise StrategyError("this looks like another database's syntax: paste an Ovid "
                                "MEDLINE strategy")
        elif (QUESTION.fullmatch(stripped) and not re.search(SUFFIX, stripped)
                and not re.search(r'[/"]', stripped)):
            raise StrategyError("this looks like a question, not an Ovid search line")
        elif re.fullmatch(r"use\s+[a-z]{3,6}", stripped, re.I):
            raise StrategyError(
                "this chooses an Ovid database, which is not a search line: remove it, "
                "because it would change which lines the numbers refer to (Synthesis Search "
                "searches PubMed)")
        elif re.fullmatch(r"freq\s*=.*", stripped, re.I):
            raise StrategyError(
                "'freq=' counts how often a word occurs in Ovid and has no PubMed "
                "equivalent: write the line without it, or leave it out")
        elif COMMAND.fullmatch(stripped):
            raise StrategyError(f"Ovid command not understood: {stripped[:40]!r}")
        else:
            parser = _Parser(_tokens(stripped), number)
            node = parser.expression()
            if parser.peek() is not None:
                left = parser.peek()[1]
                if re.fullmatch(r"\.?[a-z]{2}(?:,[a-z]{2})*\.", left, re.I):
                    raise StrategyError(f"field label not understood: {left!r}")
                raise StrategyError(f"unexpected {left!r}")
            nodes = list(_walk(node))
            bare = [n for n in nodes if isinstance(n, Term) and not n.fields]
            if bare and any(isinstance(n, Heading) for n in nodes):
                raise StrategyError(
                    "mixes subject headings with unlabelled words: a heading containing "
                    "'and' or 'or' may have been split")
            joins = any(isinstance(n, Ref) for n in nodes)
            for term in bare:
                numbers = all(re.fullmatch(r"#?\d+", w) for w in term.text.split())
                if term.text in parser.numbered and (joins or numbers):
                    line.notes.append(
                        f"searches {term.text!r} as words, " + NOT_A_LINE_NUMBER)
            line.node = node
    except StrategyError as error:
        line.error = _quoting_advice(stripped) or str(error)
    return line


def parse(lines):
    if not lines:
        raise StrategyError("empty strategy")
    parsed = [parse_line(text, number) for number, text in enumerate(lines, 1)]
    if len(parsed) > 1:
        last = parsed[-1]
        unread = next((line for line in parsed[:-1] if line.error), None)
        if unread and not last.error:
            # An unread line may mean lines were split or added, so numbers cannot be
            # trusted even where the last line seems not to need it.
            last.node, last.error = None, (
                f"not searched because line {unread.number} cannot be read: {unread.error}")
        elif not last.error and not any(isinstance(n, Ref) for n in _walk(last.node)):
            last.node, last.error = None, (
                "the last line does not join any earlier line, so the other lines would be "
                "ignored: a strategy ends with a line such as '1 and 2'")
    return parsed
