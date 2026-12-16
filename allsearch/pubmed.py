"""Compile a parsed strategy into a PubMed query.

Rule: when PubMed cannot express something exactly, the translation should not
lose records. Inside the wanted part of a search it widens; inside a NOT it
narrows the exclusion. Two exceptions, always marked "may lose records": a
three-letter stem that would otherwise stop the search is spelled out, and a
phrase holding such a stem is searched exactly instead of dropping the word. Every
departure is recorded as a note.
"""
import itertools
import math
import re
from dataclasses import dataclass

from . import ovid, shrink

ALL = object()   # "cannot express; treat as everything" (wanted side)
NONE = object()  # "cannot express; treat as nothing" (excluded side)
MIN_STEM = 4     # PubMed needs four characters before '*'
MAX_VARIANTS = 800  # enough to spell out two wildcards in one word
MAX_QUERY = 1_000_000  # characters
MAX_TRUNCATED = 256  # PubMed's own limit, from its error message
UNREADABLE = re.compile(r"[:=!@^|~\\<>;%\u2217]")  # not understood in a word
STOPWORDS = {"a", "an", "and", "as", "at", "by", "for", "from", "in", "into", "is", "it",
             "of", "on", "or", "the", "to", "with"}
SUBHEADINGS = {
    "ab": "abnormalities", "ad": "administration and dosage", "ae": "adverse effects",
    "ag": "agonists", "ai": "antagonists and inhibitors", "an": "analysis", "bl": "blood",
    "ci": "chemically induced", "co": "complications", "de": "drug effects",
    "df": "deficiency", "dg": "diagnostic imaging", "dh": "diet therapy", "di": "diagnosis",
    "dt": "drug therapy", "ec": "economics", "ed": "education", "en": "enzymology",
    "ep": "epidemiology", "et": "etiology", "ge": "genetics", "hi": "history",
    "im": "immunology", "me": "metabolism", "mi": "microbiology", "mo": "mortality",
    "mt": "methods", "nu": "nursing", "pa": "pathology", "pc": "prevention and control",
    "pd": "pharmacology", "ph": "physiology", "pk": "pharmacokinetics",
    "pp": "physiopathology", "px": "psychology", "rh": "rehabilitation",
    "rt": "radiotherapy", "su": "surgery", "th": "therapy", "to": "toxicity",
    "tu": "therapeutic use", "ur": "urine", "ve": "veterinary", "vi": "virology",
    "ah": "anatomy and histology", "cf": "cerebrospinal fluid", "cl": "classification",
    "cn": "congenital", "cy": "cytology", "eh": "ethnology", "em": "embryology",
    "es": "ethics", "gd": "growth and development", "in": "injuries", 
    "ip": "isolation and purification", "ir": "innervation", "lj": "legislation and jurisprudence",
    "og": "organization and administration", "po": "poisoning", "ps": "parasitology",
    "re": "radiation effects", "sd": "supply and distribution",
    "sn": "statistics and numerical data", "st": "standards", "td": "trends",
    "tm": "transmission", "tr": "transplantation"}
SUBHEADINGS.update({
    "aa": "analogs and derivatives", "bi": "biosynthesis", "bs": "blood supply",
    "ch": "chemistry", "cs": "chemical synthesis", "is": "instrumentation",
    "sc": "secondary", "ul": "ultrastructure"})
# Retired subheadings, searched as what PubMed itself rewrites their names to:
# radiography, radionuclide imaging, ultrasonography, secretion and utilization.
RENAMED = {"ra": "diagnostic imaging", "ri": "diagnostic imaging", "us": "diagnostic imaging",
           "se": "metabolism", "ut": "statistics and numerical data"}
SUBHEADINGS.update(RENAMED)
RETIRED = {"du": "diagnostic use"}  # no current subheading takes its place
# Ovid lists these as subject headings; in PubMed they are publication types, and "X"[mh] finds nothing
# (measured: every name below has records as [pt] and none as [mh]). PubMed's [pt] also takes in narrower
# types, which is what Ovid's exp does; [pt:noexp] is the unexploded form.
PUBLICATION_TYPES = frozenset({
    "randomized controlled trial", "controlled clinical trial", "clinical trial", "clinical trial, phase i",
    "clinical trial, phase ii", "clinical trial, phase iii", "clinical trial, phase iv", "meta-analysis",
    "systematic review", "review", "letter", "comment", "editorial", "historical article", "multicenter study",
    "case reports", "practice guideline", "guideline", "news", "equivalence trial", "pragmatic clinical trial",
    "observational study", "evaluation study", "comparative study", "validation study", "interview",
    "biography", "published erratum", "retracted publication"})
# Ovid's singular check tags are PubMed's plural headings.
CHECK_TAGS = {"animal": "Animals", "human": "Humans"}


class Untranslatable(ValueError):
    pass


@dataclass(frozen=True)
class Note:
    line: int
    effect: str  # "may add records" | "may differ" | "exclusion narrowed" | "may lose records"
    text: str
    dropped: bool = False  # something written in the strategy is not searched


def clean(text):
    return re.sub(r'[\[\]"]', " ", text).strip()


# Ovid date field -> the PubMed dates it may be (docs/date-fields-protocol.md).
DATE_TAGS = {"yr": ("dp",), "dp": ("dp",), "ep": ("epdat",), "dt": ("crdt", "edat"),
             "dc": ("crdt", "edat"), "ez": ("crdt", "edat"), "ed": ("edat", "dcom")}


def _last_day(year, month):
    if month == 2:
        return 29 if year % 4 == 0 and (year % 100 != 0 or year % 400 == 0) else 28
    return 30 if month in (4, 6, 9, 11) else 31


def _join(op, parts):
    if len(parts) == 1:
        return parts[0]
    # Lines that repeat earlier lines can double the query at every step.
    if sum(map(len, parts)) > MAX_QUERY:
        raise Untranslatable("the query would be too long: lines repeat one another")
    return "(" + f" {op} ".join(parts) + ")"


class Compiler:
    def __init__(self, lines, headings=None, classes=None):
        self.lines = {line.number: line for line in lines}
        self.headings = headings or {}  # lower-case name: MeSH heading to search
        self.classes = classes or {}  # lower-case name: narrower drug-action headings
        self.notes = {}
        self.variants = set()  # spellings we generated; PubMed need not know them
        self._cache = {}
        self._widening = 0  # inside a part that may safely be left out
        self.compact = False  # widen truncated spellings: the query would be too large

    def note(self, line, effect, text, dropped=False):
        self.notes[Note(line, effect, text, dropped)] = None

    def query(self, node=None, line=None, wanted=True):
        """PubMed text for a line number or a node. Fails if nothing remains."""
        if node is None:
            line = line or max(self.lines)
            node = ovid.Ref(line)
        result = self.compile(node, wanted, line or 0)
        if not self.compact and self._too_large(result):
            self.compact = True
            self.notes, self.variants, self._cache = {}, set(), {}
            result = self.compile(node, wanted, line or 0)
        if self._too_large(result):
            result = shrink.shorter(result)  # same meaning, fewer wildcards
        if self._too_large(result):
            raise Untranslatable(
                f"line {line}: more truncated words than PubMed can search: it needs {result.count('*')} "
                f"wildcards (*) and PubMed allows {MAX_TRUNCATED}. To run it, split one long OR group "
                "into two searches and merge their records")
        if result is ALL or result is NONE:
            raise Untranslatable(f"line {line}: nothing in it can be expressed in PubMed")
        return result

    @staticmethod
    def _too_large(result):
        return isinstance(result, str) and result.count("*") > MAX_TRUNCATED

    def beyond(self, keep, drop):
        """What "keep not drop" really excludes when keep is one of drop's own conditions.

        "54 not 55", where 55 is "limit 54 to english language", is "54 not english": the
        same records. Excluding all of 55 instead meant translating line 54 again as an
        exclusion, far narrower than the line kept, and most of what should go stayed in.
        """
        if not isinstance(keep, ovid.Ref):
            return drop
        others, found, seen = [], False, set()
        waiting = [drop]
        while waiting:
            node = waiting.pop(0)
            if isinstance(node, ovid.Ref):
                if node.line == keep.line:
                    found = True
                    continue
                target = self.lines[node.line]
                if (not target.error and node.line not in seen and isinstance(target.node, ovid.Bool)
                        and target.node.op == "and"):
                    seen.add(node.line)
                    waiting[:0] = target.node.parts
                    continue
            elif isinstance(node, ovid.Bool) and node.op == "and":
                waiting[:0] = node.parts
                continue
            others.append(node)
        if not (found and others):
            return drop
        return others[0] if len(others) == 1 else ovid.Bool("and", tuple(others))

    def compile(self, node, wanted, line):
        if isinstance(node, ovid.Ref):
            key = (node.line, wanted)
            if key not in self._cache:
                target = self.lines[node.line]
                if target.error:
                    raise Untranslatable(f"line {node.line}: {target.error}")
                self._cache[key] = self.compile(target.node, wanted, node.line)
            return self._cache[key]
        if isinstance(node, ovid.Bool):
            parts = [self.compile(p, wanted, line) for p in node.parts]
            return self.boolean(node.op, parts, line)
        if isinstance(node, ovid.Not):
            keep = self.compile(node.keep, wanted, line)
            drop = self.compile(self.beyond(node.keep, node.drop), not wanted, line)
            if drop is NONE:
                self.note(line, "may add records", "nothing is excluded on this line: the "
                          "exclusion could not be expressed in PubMed", dropped=True)
                return keep
            if drop is ALL:
                return NONE
            if keep is NONE:
                return NONE
            kept = "all[sb]" if keep is ALL else keep
            if len(kept) + len(drop) > MAX_QUERY:
                raise Untranslatable("the query would be too long: lines repeat one another")
            return f"({kept} NOT {drop})"
        if isinstance(node, ovid.Term):
            return self.term(node, wanted, line)
        if isinstance(node, ovid.Heading):
            return self.heading(node, wanted, line)
        if isinstance(node, ovid.Adj):
            return self.adjacent(node, wanted, line)
        if isinstance(node, ovid.Dates):
            if node.field == "ed":
                return self.entry_date(node.start, node.end, wanted, line)
            if not wanted:
                # A wider publication date inside NOT would remove records Ovid keeps.
                self.note(line, "exclusion narrowed", "excluded publication-year limit left "
                          "out: PubMed's publication date may take in more than Ovid's year",
                          dropped=True)
                return NONE
            return f'("{node.start}"[dp] : "{node.end}"[dp])'
        if isinstance(node, ovid.UnsupportedLimit):
            child = self.compile(node.child, wanted, line)
            effect = "may add records" if wanted else "exclusion narrowed"
            self.note(line, effect, f"limit not translated: {node.text}", dropped=True)
            return child if wanted else NONE
        raise Untranslatable(f"line {line}: unknown node {type(node).__name__}")

    def years(self, text, fields, wanted, line):
        """Ovid .yr./.dp. with a year or a range of years; anything else is refused."""
        found = re.fullmatch(r"(\d{4})(?:\s*[-:]\s*(\d{4}))?", text.strip())
        if not found:
            raise Untranslatable(
                f"line {line}: cannot read {text!r} as a year or a range such as 2015-2020")
        first, last = found.group(1), found.group(2) or found.group(1)
        if int(first) > int(last):
            raise Untranslatable(f"line {line}: the range {first}-{last} runs backwards")
        if not wanted:
            self.note(line, "exclusion narrowed", "excluded publication-year line left out: "
                      "PubMed's publication date may take in more than Ovid's year",
                      dropped=True)
            return NONE
        self.note(line, "may differ", "Ovid year searched as PubMed publication date [dp], "
                  "which also takes in electronic publication dates")
        return f'("{first}/01/01"[dp] : "{last}/12/31"[dp])'

    def date_list(self, text, fields, wanted, line):
        """A year, month or day searched in several date fields: every PubMed date they could be."""
        found = re.fullmatch(r"([0-9]{4})([0-9]{2})?([0-9]{2})?([*$]?)", text)
        year, month, day, truncated = found.groups() if found else (None,) * 4
        if (not found or (month and not day and not truncated) or (month and not 1 <= int(month) <= 12)
                or (day and not 1 <= int(day) <= _last_day(int(year), int(month)))):
            raise Untranslatable(f"line {line}: cannot read {text!r} as a date in .{','.join(sorted(fields))}.")
        if not wanted:
            self.note(line, "exclusion narrowed", "excluded date line left out: PubMed's dates may take "
                      "in more than Ovid's", dropped=True)
            return NONE
        start = f"{year}/{month or '01'}/{day or '01'}"
        end = f"{year}/{month or '12'}/{day or _last_day(int(year), int(month or 12)):>02}"
        tags = list(dict.fromkeys(t for f, several in DATE_TAGS.items() if f in fields for t in several))
        self.note(line, "may add records", "Ovid date fields searched as PubMed "
                  + " OR ".join(f"[{t}]" for t in tags))
        return _join("OR", [f'("{start}"[{t}] : "{end}"[{t}])' for t in tags])

    def entry_date(self, start, end, wanted, line):
        """Ovid's entry date matched neither PubMed date alone, so use both safely."""
        ranges = [f'("{start}"[{tag}] : "{end}"[{tag}])' for tag in ("edat", "dcom")]
        if wanted:
            self.note(line, "may add records",
                      "Ovid entry date searched as PubMed entry date OR completion date")
            return _join("OR", ranges)
        self.note(line, "exclusion narrowed",
                  "excluded entry date required on both PubMed entry and completion date")
        return _join("AND", ranges)

    def boolean(self, op, parts, line):
        absorbing, neutral = (ALL, NONE) if op == "or" else (NONE, ALL)
        if any(p is absorbing for p in parts):
            return absorbing
        kept = list(dict.fromkeys(p for p in parts if p is not neutral))
        if not kept:
            return neutral
        if len(kept) < len([p for p in parts]) and any(p is neutral for p in parts):
            self.note(line, "may add records" if neutral is ALL else "exclusion narrowed",
                      f"a part of this {op.upper()} could not be expressed and was left out",
                      dropped=True)
        return _join(op.upper(), kept)

    def heading(self, node, wanted, line):
        tag = "majr" if node.major else "mh"
        if not node.explode:
            tag += ":noexp"
        name = clean(node.name)
        if not node.subheadings and name.lower() in PUBLICATION_TYPES:
            self.note(line, "may differ",
                      f"{name}/ is a publication type in PubMed, searched as [pt]")
            return f'"{name}"[pt]' if node.explode else f'"{name}"[pt:noexp]'
        if not node.subheadings and name.lower() in CHECK_TAGS:
            self.note(line, "may differ",
                      f"{name}/ is the check tag {CHECK_TAGS[name.lower()]} in PubMed")
            name = CHECK_TAGS[name.lower()]
        found = self.headings.get(name.lower()) if wanted else None
        if found:
            self.note(line, "may add records",
                      f"{name}/ is not a heading PubMed recognises; searched as {found}/")
            name = found
        if not node.subheadings:
            if wanted and node.explode and not node.major:
                # Without drugs indexed by their action, translated drug-class
                # headings lost records the original searches had retrieved.
                action = f'"{name}"[pa]'
                self.note(line, "may add records",
                          f"exp {name}/ also searched as a pharmacological action [pa]")
                narrower = self.classes.get(name.lower(), [])
                if narrower:
                    self.note(line, "may add records",
                              f"exp {name}/ also searched as its narrower pharmacological "
                              f"actions: {', '.join(narrower)}")
                actions = [action] + [f'"{clean(n)}"[pa]' for n in narrower]
                return _join("OR", [f'"{name}"[{tag}]'] + actions)
            return f'"{name}"[{tag}]'
        unknown = [s for s in node.subheadings if s not in SUBHEADINGS and s not in RETIRED]
        if unknown:
            raise Untranslatable(f"line {line}: unknown subheading code {unknown}")
        old = [s for s in node.subheadings if s in RENAMED or s in RETIRED]
        if old and not wanted:
            self.note(line, "exclusion narrowed",
                      f"excluded {name}/ with a retired subheading left out", dropped=True)
            return NONE
        if any(s in RETIRED for s in old):
            self.note(line, "may add records",
                      f"{name}/: 'diagnostic use' is retired, so the heading is searched "
                      "with any subheading")
            return f'"{name}"[{tag}]'
        for code in old:
            self.note(line, "may add records",
                      f"{name}/: retired subheading {code} searched as {RENAMED[code]}")
        if not wanted and tag in ("mh", "majr"):
            # PubMed would also take in narrower subheadings and so exclude too much.
            self.note(line, "exclusion narrowed",
                      f"excluded exp {name}/ with a subheading: narrower headings kept")
            tag += ":noexp"
        searched = dict.fromkeys(SUBHEADINGS[s] for s in node.subheadings)
        return _join("OR", [f'"{name}/{s}"[{tag}]' for s in searched])

    # ---- free text -----------------------------------------------------

    def term(self, node, wanted, line):
        fields = set(node.fields) or {"mp"}
        text = clean(node.text)
        if fields <= {"pt"}:
            text = re.sub(r"(?<=\w{4})\$$", "*", text)
            if re.search(r"[?#$]|\*(?!$)", text):
                raise Untranslatable(f"line {line}: {text!r}: wildcard not understood in .pt.")
        if fields <= {"sh", "fs", "xs"}:
            codes = fields <= {"fs", "xs"} and "," in text
            if re.search(r"[*$?#]", text) or codes:
                raise Untranslatable(
                    f"line {line}: {text!r}: a wildcard or a list is not understood in "
                    f".{'/'.join(sorted(fields))}.")
        if fields <= {"pt"}:
            # Ovid's .pt. is the exact type. Measured 3 December 2026 on 29 strategies:
            # no original record lost, 389 of 221,671 records fewer (reports/pt-exact.json).
            return f'"{text}"[pt:noexp]'
        if fields <= {"sh"}:
            if wanted and text.lower() == "humans":
                self.note(line, "may differ", "PubMed records not yet given MeSH headings "
                          "(recent ones) have no Humans heading, so this narrows them out")
            return f'"{text}"[mh:noexp]'
        if fields <= {"fs", "xs"}:
            if "xs" in fields:
                self.note(line, "may differ", "exploded subheading searched with PubMed [sh], "
                          "which includes narrower subheadings")
            name = SUBHEADINGS.get(text.lower(), text if len(text) > 2 else None)
            if not name:
                raise Untranslatable(f"line {line}: unknown subheading code {text!r}")
            if text.lower() in RENAMED:
                if not wanted:
                    self.note(line, "exclusion narrowed",
                              f"excluded retired subheading left out: {text}", dropped=True)
                    return NONE
                self.note(line, "may add records",
                          f"retired subheading {text} searched as {name}")
            if "xs" in fields:
                return f'"{name}"[sh]'
            if not wanted:
                return f'"{name}"[sh:noexp]'
            self.note(line, "may add records", "PubMed [sh] also includes narrower subheadings")
            return f'"{name}"[sh]'
        if fields <= {"rn"}:
            return self.substance(text, wanted, line)
        if fields <= {"au"}:
            return self.author(text, wanted, line)
        if not wanted and fields <= set(DATE_TAGS) and re.fullmatch(r"[12][*$]", text):
            # "not (1$ or 2$).ed." keeps records with no date yet; without it more are kept.
            self.note(line, "exclusion narrowed", "excluded 'has any date' line left out", dropped=True)
            return NONE
        if fields <= set(DATE_TAGS) and not (fields == {"ed"} or (fields <= {"yr", "dp"} and text[-1:] not in "*$")):
            return self.date_list(text, fields, wanted, line)
        if fields <= {"ed"}:
            year = re.fullmatch(r"(\d{4})[*$]?", text)
            if not year:
                raise Untranslatable(f"line {line}: cannot read entry date {text!r}")
            return self.entry_date(f"{year.group(1)}/01/01", f"{year.group(1)}/12/31",
                                   wanted, line)
        if fields <= {"la"}:
            self.note(line, "may differ", "Ovid English-language limit searched as PubMed [la]")
            return "english[la]"
        if fields <= {"yr", "dp"}:
            return self.years(text, fields, wanted, line)
        if fields & {"pt", "sh", "fs", "xs", "rn", "au", "la", *DATE_TAGS}:
            raise Untranslatable(f"line {line}: unsupported field mix {sorted(fields)}")
        if "ti" in fields and fields <= {"ti", "kw", "kf"} and fields != {"ti"}:
            # Title plus keywords: search each, never widen to the abstract.
            parts = [self.term(ovid.Term(node.text, (f,)), wanted, line)
                     for f in ("ti", "kf")]
            return self.boolean("or", parts, line)
        if fields & {"kw", "kf"} and fields & {"ab", "tw"} and fields <= {"ti", "ab", "tw", "kw", "kf"}:
            # [tiab] does not search keywords: search the text fields and the keywords apart.
            text_fields = tuple(sorted(fields - {"kw", "kf"}))
            parts = [self.term(ovid.Term(node.text, text_fields), wanted, line),
                     self.term(ovid.Term(node.text, ("kf",)), wanted, line)]
            return self.boolean("or", parts, line)
        tag = self.tag(fields, wanted, line)
        if tag is None:
            return NONE
        # PubMed reads a bracket outside quotes as query grouping: one such word
        # silently emptied most of a long OR.
        words = re.sub(r"[(){}]", " ", text).split()
        words = [re.sub(r":(\d*)$", r"*\1", w) for w in words]  # Ovid ':' truncates
        if not words:
            return self.give_up(text, line, False, ALL if wanted else NONE, "no searchable word")
        text = " ".join(words)
        if len(words) == 1:
            return self.word(words[0], tag, wanted, line)
        has_wildcard = bool(re.search(r"[*$?#]", text))
        if not wanted:
            if re.search(r"[?#]", text) or not self._stems_ok(words):
                self.note(line, "exclusion narrowed", f"excluded phrase left out: {text}",
                          dropped=True)
                return NONE
            self.note(line, "exclusion narrowed", f"excluded phrase searched exactly: {text}")
            return f'"{text.replace("$", "*")}"[{tag}]'
        if self.short_stem(words):
            # Dropping the stem searched "brain dea*" as "brain": hundreds of times too wide.
            phrase = text.replace("$", "*")
            self.note(line, "may lose records",
                      f"{text}: searched as PubMed's exact phrase, because it cannot truncate "
                      f"{MIN_STEM - 1} letters on their own")
            return f'"{phrase}"[{tag}]'
        if not has_wildcard and tag in ("ti", "tiab"):
            self.note(line, "may add records", f"phrase searched as adjacent words, any order: {text}")
            return f'"{text}"[{tag}:~0]'
        self.note(line, "may add records", f"phrase searched as separate words joined by AND: {text}")
        if any(w.lower() == "a" for w in words[1:]):
            self.note(line, "may add records", f"{text}: the letter 'a' is left out, because "
                      "PubMed does not search it on its own", dropped=True)
        parts = [self.word(w, tag, True, line, soft=True) for w in words
                 if w.lower() not in STOPWORDS]
        return self.boolean("and", parts or [ALL], line)

    def tag(self, fields, wanted, line):
        if fields == {"ti"}:
            return "ti"
        if not wanted:
            # Every other PubMed field is at least as wide as the Ovid one, so
            # excluding on it could remove records the original keeps.
            self.note(line, "exclusion narrowed", "excluded term in a wider PubMed field left "
                      "out", dropped=True)
            return None
        if fields & {"mp", "af"}:
            self.note(line, "may differ", "Ovid .mp./.af. searched in PubMed [all], which is wider: it also covers author, affiliation and journal fields")
            return "all"
        if fields & {"ot", "hw", "nm"}:
            self.note(line, "may differ", "Ovid original title, heading word and substance "
                      "name fields searched in PubMed [all], which is much wider: every field is searched, "
                      "including author, affiliation and journal")
            return "all"
        if fields <= {"kw", "kf"}:
            self.note(line, "may differ", "Ovid keyword fields searched in PubMed [ot]")
            return "ot"
        if "tw" in fields:
            self.note(line, "may differ", "Ovid .tw. also searches heading words and substance names, "
                      "which PubMed [tiab] does not: this line may lose records")
        else:
            self.note(line, "may add records", "title/abstract fields searched in PubMed [tiab] (which does not search keywords)")
        return "tiab"

    def author(self, text, wanted, line):
        """Ovid .au.: a person or a group named as author."""
        if not wanted:
            self.note(line, "exclusion narrowed", f"excluded .au. term left out: {text}",
                      dropped=True)
            return NONE
        if re.search(r"[*$?#]", text):
            raise Untranslatable(f"line {line}: {text!r}: wildcard in an .au. term")
        self.note(line, "may differ", f"{text}.au. searched as author and corporate author")
        return _join("OR", [f'"{text}"[{tag}]' for tag in ("au", "cn")])

    def substance(self, text, wanted, line):
        """Ovid .rn.: a registry number or a substance name."""
        if not wanted:
            self.note(line, "exclusion narrowed", f"excluded .rn. term left out: {text}",
                      dropped=True)
            return NONE
        if re.search(r"[*$?#]", text):
            raise Untranslatable(f"line {line}: {text!r}: wildcard in a .rn. term")
        self.note(line, "may differ", f"{text}.rn. searched as registry number, substance "
                  "name or subject heading")
        return _join("OR", [f'"{text}"[{tag}]' for tag in ("rn", "nm", "mh:noexp")])

    @staticmethod
    def short_stem(words):
        """A phrase with plain end truncation, its shortest stem three letters long."""
        if not all(re.fullmatch(r"[^*$?#]+[*$]?", w) and not UNREADABLE.search(w)
                   for w in words):
            return False
        stems = [len(w) - 1 for w in words if w[-1] in "*$"]
        return bool(stems) and min(stems) == MIN_STEM - 1

    @staticmethod
    def _stems_ok(words):
        return all(len(w.rstrip("*$0123456789")) >= MIN_STEM
                   for w in words if re.search(r"[*$]", w))

    def word(self, word, tag, wanted, line, soft=False):
        """One word, possibly with Ovid wildcards. soft: failure may be dropped."""
        failed = ALL if wanted else NONE
        if UNREADABLE.search(word):
            return self.give_up(word, line, soft, failed, "symbol not understood")
        if "?" in word or "#" in word:
            return self.wildcard(word, tag, wanted, line, soft)
        match = re.fullmatch(r"(.*?)[*$](\d*)", word)
        if not match:
            inner = re.fullmatch(r"([A-Za-z0-9]{2,})[*$]([A-Za-z0-9]{2,})", word)
            if inner and wanted:
                head, tail = inner.groups()
                self.note(line, "may differ",
                          f"{word}: wildcard inside a word searched as {head}{tail}, "
                          f"or {head} and {tail}")
                self.variants.add((head + tail).lower())
                return f"({head}{tail}[{tag}] OR ({head}[{tag}] AND {tail}[{tag}]))"
            if re.search(r"[*$]", word):
                return self.give_up(word, line, soft, failed, "wildcard inside a word")
            return f"{word}[{tag}]"
        stem, limit = match.groups()
        if stem[:1] in ("*", "$"):  # Ovid has no left truncation: a slip in the strategy
            self.note(line, "may differ", f"{word}: wildcard before the word ignored")
            stem = stem.lstrip("*$")
            word = word.lstrip("*$")
        if (len(stem) == MIN_STEM - 1 and stem.isalnum() and wanted and not soft
                and not self._widening):
            # Otherwise the search would be refused. Other endings are lost, and said so.
            forms = [stem, stem + "s", stem + "es"]
            self.variants.update(f.lower() for f in forms)
            self.note(line, "may lose records",
                      f"{word}: PubMed needs {MIN_STEM} letters before '*', so only "
                      f"{', '.join(forms)} are searched")
            return _join("OR", [f"{f}[{tag}]" for f in forms])
        if len(stem) < MIN_STEM:
            return self.give_up(word, line, soft, failed,
                                f"fewer than {MIN_STEM} letters before the wildcard")
        if re.search(r"[*$]", stem):
            return self.give_up(word, line, soft, failed, "wildcard inside a word")
        if limit:
            if not wanted:
                self.note(line, "exclusion narrowed",
                          f"excluded limited truncation left out: {word}", dropped=True)
                return NONE
            self.note(line, "may add records", f"limited truncation widened: {word}")
        return f"{stem}*[{tag}]"

    def give_up(self, word, line, soft, failed, reason):
        if soft or failed is NONE:
            effect = "may add records" if failed is ALL else "exclusion narrowed"
            self.note(line, effect, f"{word} left out: {reason}", dropped=True)
            return failed
        raise Untranslatable(f"line {line}: {word!r}: {reason}")

    def wildcard(self, word, tag, wanted, line, soft):
        """Ovid '?' (zero or one character) and '#' (exactly one)."""
        failed = ALL if wanted else NONE
        if not wanted:
            return self.give_up(word, line, soft, NONE, "wildcard in an excluded term")
        marks = list(re.finditer(r"[?#]", word))
        first = marks[0]
        prefix, rest = word[:first.start()], word[first.end():].rstrip("*$")
        # With too short a stem to widen to, spelling out is the only way to say it; that
        # needs two real letters, and a digit's neighbours could be digits we do not spell.
        letters = re.sub(r"[?#*$]", "", word)
        short = len(prefix) < MIN_STEM and len(letters) >= 2 and letters.isalpha()
        if self.compact and word.endswith(("*", "$")) and len(prefix) >= MIN_STEM:
            self.note(line, "may add records", f"{word} widened to {prefix}*: spelling it out "
                      "would make the query too large for PubMed")
            return f"{prefix}*[{tag}]"
        if len(marks) > 1 or len(rest) >= 3 or short:
            variants = self.spellings(word)
            if variants:
                self.note(line, "may differ", f"{word} spelled out as {len(variants)} variants")
                self.variants.update(v.lower() for v in variants)
                return _join("OR", [f"{v}[{tag}]" for v in variants])
        if len(prefix) >= MIN_STEM:
            self.note(line, "may add records", f"{word} widened to {prefix}*")
            return f"{prefix}*[{tag}]"
        return self.give_up(word, line, soft, failed, "wildcard cannot be expressed")

    @staticmethod
    def spellings(word):
        """Every spelling of a word with '?' or '#', or None if that is not possible."""
        core = word.rstrip("*$")
        truncated = core != word
        if re.search(r"[*$]", core):
            return None
        letters = list("abcdefghijklmnopqrstuvwxyz")
        choices = {"?": ["", "-"] + letters, "#": ["-"] + letters}
        pieces = [choices.get(p, [p]) for p in re.split(r"([?#])", core)]
        if math.prod(len(p) for p in pieces) > MAX_VARIANTS:
            return None
        words = list(dict.fromkeys("".join(c) for c in itertools.product(*pieces)))
        if truncated:
            if min(len(w) for w in words) < MIN_STEM:
                return None
            words = [w + "*" for w in words]
        return words

    def adjacent(self, node, wanted, line):
        choices = [self._plain_words(p) for p in node.parts]
        fields = [self._fields(p) for p in node.parts]
        plain = all(choices) and len({frozenset(f) for f in fields}) == 1
        tag = None
        # Proximity searches title and abstract only, so no other field may be dropped.
        if plain and fields[0] and fields[0] <= {"ti", "ab", "tw", "kf", "kw"}:
            tag = "ti" if fields[0] == {"ti"} else "tiab" if fields[0] & {"ab", "tw", "ti"} else None
        if not wanted:
            if tag == "ti" and node.distance == 1:
                phrases = [f'"{" ".join(c)}"[ti]' for c in itertools.product(*choices)]
                self.note(line, "exclusion narrowed", "excluded adjacency searched as exact phrase")
                return _join("OR", phrases)
            self.note(line, "exclusion narrowed", "excluded adjacency left out", dropped=True)
            return NONE
        combos = 1
        for choice in choices:
            combos *= len(choice) if choice else 0
        if tag and 0 < combos <= 25:
            # Ovid allows the gap between each pair of words; PubMed counts them together.
            gap = (node.distance - 1) * (len(choices) - 1)
            self.note(line, "may add records", f"adj{node.distance} searched as proximity ~{gap}")
            found = [f'"{" ".join(c)}"[{tag}:~{gap}]' for c in itertools.product(*choices)]
            if fields[0] & {"kf", "kw"}:
                self.note(line, "may add records",
                          "keywords have no proximity search: also searched with AND")
                found.append(_join("AND", [_join("OR", [f"{w}[ot]" for w in choice])
                                           for choice in choices]))
            return _join("OR", found)
        self.note(line, "may add records", f"adj{node.distance} widened to AND")
        parts = []
        for part in node.parts:
            self._widening += 1
            try:
                parts.append(self.compile(part, True, line))
            except Untranslatable as error:
                self.note(line, "may add records", f"part of an adjacency left out ({error})",
                          dropped=True)
                parts.append(ALL)
            finally:
                self._widening -= 1
        return self.boolean("and", parts, line)

    @staticmethod
    def _plain_words(node):
        """Single words without wildcards, or None."""
        items = node.parts if isinstance(node, ovid.Bool) and node.op == "or" else (node,)
        if all(isinstance(i, ovid.Term) and re.fullmatch(r"[A-Za-z0-9\-']+", i.text)
               for i in items):
            return [i.text for i in items]
        return None

    @staticmethod
    def _fields(node):
        items = node.parts if isinstance(node, ovid.Bool) else (node,)
        return set().union(*(set(getattr(i, "fields", ())) for i in items))


def translate(lines, final=None, headings=None, classes=None):
    """Return (query, notes) for a list of strategy line strings."""
    compiler = Compiler(ovid.parse(lines), headings, classes)
    query = compiler.query(line=final)
    return query, list(compiler.notes)
