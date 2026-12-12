"""Copy each review's MEDLINE strategy and included-study PubMed IDs. docs/published-protocol.md.

    python -I scripts/published_extract.py <data folder outside the repository>

Writes reviews.json in that folder. Nothing in a strategy is corrected: white space is
collapsed, and the line numbers are taken off.
"""
import json
import re
import sys
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from pathlib import Path

BLOCKS = ("p", "br", "li", "h1", "h2", "h3", "h4", "tr", "div", "list-item", "break", "title")


OTHER = re.compile(r"(ovid )?(embase|apa psycinfo|psycinfo|cinahl|central|cochrane)\b", re.I)


def clean(text):
    return re.sub(r"\s+", " ", text).strip()


class Lines(HTMLParser):
    """The text of an HTML page as one string per block."""

    def __init__(self):
        super().__init__()
        self.out, self.skip, self.lists = [""], 0, []

    def handle_starttag(self, tag, attrs):
        self.skip += tag in ("script", "style")
        if tag in BLOCKS:
            self.out.append("")
        if tag == "ol":
            self.lists.append(int(dict(attrs).get("start") or 1) - 1)
        elif tag == "ul":
            self.lists.append(None)
        elif tag == "li" and self.lists and self.lists[-1] is not None:
            self.lists[-1] += 1
            self.out[-1] = f"{self.lists[-1]}. "
        elif tag in ("td", "th"):
            self.out[-1] += " "

    def handle_endtag(self, tag):
        self.skip -= tag in ("script", "style")
        if tag in ("ol", "ul") and self.lists:
            self.lists.pop()
        if tag in BLOCKS:
            self.out.append("")

    def handle_data(self, data):
        if not self.skip:
            self.out[-1] += data


def xml_lines(node):
    """Blocks of an XML element; items of an ordered list are given their numbers."""
    out = [""]

    def walk(el):
        block = el.tag in BLOCKS
        if block:
            out.append("")
        if el.tag == "list":
            for number, item in enumerate(el.findall("list-item"), 1):
                out.append(f"{number}. " + clean("".join(item.itertext())))
                out.append("")
        else:
            out[-1] += el.text or ""
            if el.tag in ("td", "th"):
                out[-1] += " "
            for child in el:
                walk(child)
        if block:
            out.append("")
        out[-1] += el.tail or ""

    walk(node)
    return out


def numbered(blocks):
    """The first run of lines numbered 1, 2, 3 ... whether one per block or several in one."""
    found, expected = [], 1
    for block in filter(None, (clean(b) for b in blocks)):
        rest, taken = block, False
        while True:
            start = re.match(rf"#?{expected}[.):]? +(?=\S)", rest)
            if not start:
                break
            rest = rest[start.end():]
            # the next number, when it follows the end of a line inside the same block
            cut = re.search(rf"(?<=[/.)\]0-9*$?]) +(?=#?{expected + 1}[.):]? +\S)", rest)
            if "." in start.group(0):  # "23. " is a line number whatever the line before ends with
                dotted = re.search(rf" +(?={expected + 1}\. +\S)", rest)
                cut = min(filter(None, (cut, dotted)), key=lambda m: m.start(), default=None)
            found.append(rest[:cut.start()] if cut else rest)
            expected, taken = expected + 1, True
            if not cut:
                break
            rest = rest[cut.end():]
        if found and not taken:
            break
    return found


def without_counts(lines):
    """Some appendices print Ovid's record count after each line."""
    count = r" +\(?\d[\d,]*\)?$"
    if lines and sum(bool(re.search(count, x)) for x in lines) >= 0.9 * len(lines):
        return [re.sub(count, "", x) for x in lines]
    return lines


def pubmed_syntax(lines):
    return any(re.search(r"\[(mesh|tw|tiab|title/abstract)\]|Field:", x, re.I) for x in lines)


def medline_blocks(folder, number, root):
    """The blocks that follow the first MEDLINE heading, and where they were."""
    page = folder / f"PMC{number}-SUP-01-searchStrategy.html"
    if page.exists():
        parser = Lines()
        parser.feed(page.read_text(encoding="utf-8"))
        for i, block in enumerate(parser.out):
            if re.search(r"medline", block, re.I) and len(clean(block)) < 200:
                if numbered(parser.out[i + 1:]):
                    return parser.out[i + 1:], "supplement"
        # no heading names the database, but a note after the only strategy says it is MEDLINE's
        if any(re.search(r"filter for MEDLINE", block) for block in parser.out):
            return parser.out, "supplement, database named after it"
        return [], "supplement"
    for app in list(root.iter("app")) + list(root.iter("sec")):
        title = app.find("title")
        if title is not None and re.search(r"medline", "".join(title.itertext()), re.I):
            blocks = [b for child in app if child.tag != "title" for b in xml_lines(child)]
            if numbered(blocks):
                return blocks, "article text"
    for app in root.iter("app"):
        blocks = [b for child in app if child.tag != "title" for b in xml_lines(child)]
        for i, block in enumerate(blocks):
            if re.match(r"(ovid )?medline\b", clean(block), re.I) and len(clean(block)) < 250:
                after = blocks[i + 1:]
                first = next((j for j, b in enumerate(after) if re.match(r"#?1[.):]? ", clean(b))), None)
                if first is not None and not any(OTHER.match(clean(b)) for b in after[:first]) and numbered(after):
                    return after, "article text"
    return [], "article text"


def pmids_of(refs):
    return sorted({e.text.strip() for ref in refs for e in ref.iter("pub-id")
                   if e.get("pub-id-type") == "pmid" and e.text}, key=int)


def included(root):
    for group in root.iter("ref-list"):
        title = group.find("title")
        if title is not None and re.search(r"studies included in this review", "".join(title.itertext()), re.I):
            return pmids_of(group.iter("ref")), "reference list of included studies"
    cited = set()
    for sec in root.iter("sec"):
        title = sec.find("title")
        if title is not None and clean("".join(title.itertext())).lower() == "included studies":
            cited.update(r for x in sec.iter("xref") if x.get("ref-type") == "bibr"
                         for r in x.get("rid", "").split())
    return pmids_of(r for r in root.iter("ref") if r.get("id") in cited), "cited under Included studies"


def main(folder):
    folder, out = Path(folder), []
    for number in json.loads((folder / "ids.json").read_text(encoding="utf-8")):
        root = ET.parse(folder / f"PMC{number}.xml").getroot()
        title = clean("".join(root.find(".//article-title").itertext()))
        blocks, where = medline_blocks(folder, number, root)
        strategy = without_counts(numbered(blocks))
        if pubmed_syntax(strategy):
            strategy = []
        pmids, how = included(root)
        results = any(t.text and re.match(r"(main )?results$", clean("".join(t.itertext())), re.I)
                      for t in root.find(".//body").iter("title"))
        why = "" if results or pmids else "no results section (a protocol or editorial)"
        why = why or ("" if len(strategy) >= 3 else "no numbered MEDLINE strategy found")
        why = why or ("" if len(pmids) >= 5 else f"{len(pmids)} included-study IDs")
        out.append({"id": f"PMC{number}", "title": title, "strategy_from": where, "included_from": how,
                    "query_lines": strategy, "included": pmids, "left_out": why})
    (folder / "reviews.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    for r in out:
        print(r["id"], len(r["query_lines"]), len(r["included"]), r["left_out"])


if __name__ == "__main__":
    main(sys.argv[1])
