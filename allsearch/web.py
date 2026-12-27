"""A page on this computer for trying a search.

Paste an Ovid MEDLINE strategy, see how each line is translated or why it is
refused, then run it on PubMed, and on ClinicalTrials.gov if you give it terms.
It listens on 127.0.0.1 only, uses no scripts and writes nothing to disk. What is read
from a WHO export dropped on it (the chosen fields, not the file) is held in memory, the
last few, until the page is stopped.
"""
import base64
import datetime as dt
import hashlib
import json
import math
import re
import threading
import time
from collections import OrderedDict
from html import escape
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, quote_plus, urlsplit

from . import (coverage_view, downloads, eutils, europepmc, europepmc_view, export, forms, ictrp,
               ictrp_view, inputs, isrctn, ctis, euctr, lint, merge, ovid, pubmed, receipt, registry,
               report, scoreboard_view, studies_view, xray)

ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = ROOT / "data" / "benchmark" / "clef2019-intervention-dev.json"
SCOREBOARD = ROOT / "reports" / "scoreboard.json"
COVERAGE = ROOT / "reports" / "coverage.json"
GAPS = ROOT / "reports" / "coverage-gaps.json"
MAX_BODY = 200_000
MAX_UPLOAD = ictrp.MAX_BYTES + 1_000_000  # a WHO export; nothing is written to disk
MAX_LINE_CHARS = 20_000  # one line of a strategy
KEPT_UPLOADS = 12
MAX_LINES = 400
MAX_PMIDS = 500
SHOWN = 20  # records listed under a run
LISTED = 12  # things left out that are named at the top of a page
LINK_LIMIT = 2000  # longer queries do not fit in a web address
REGISTRY_FIELDS = (("condition", "Condition or disease"),
                   ("intervention", "Intervention or treatment"),
                   ("other", "Other words"))

CSS = report.CSS + """
:root{--bg:#f7f8fa;--card:#fff;--ink:#111827;--mut:#4b5563;--line:#d9dee8;--good:#0a6b46;
--bad:#b3202a;--warn:#8a5a00;--accent:#2f4ac2;--accent2:#2f4ac2;--on:#fff;--soft:#eef1fb;
--shadow:0 1px 2px rgba(16,24,40,.05)}
@media (prefers-color-scheme:dark){:root:not([data-theme=light]){--bg:#0d1117;--card:#161b22;
--ink:#e6edf3;--mut:#9aa4b2;--line:#2a313c;--good:#4cc38a;--bad:#ff8f8a;--warn:#e5b454;
--accent:#8fa8ff;--accent2:#8fa8ff;--on:#0d1117;--soft:#1b2433;--shadow:0 1px 2px rgba(0,0,0,.5)}}
:root[data-theme=dark]{--bg:#0d1117;--card:#161b22;--ink:#e6edf3;--mut:#9aa4b2;--line:#2a313c;
--good:#4cc38a;--bad:#ff8f8a;--warn:#e5b454;--accent:#8fa8ff;--accent2:#8fa8ff;--on:#0d1117;
--soft:#1b2433;--shadow:0 1px 2px rgba(0,0,0,.5);--field:#8795a8}
body{font:15px/1.6 system-ui,-apple-system,'Segoe UI',Roboto,sans-serif;-webkit-font-smoothing:antialiased;
font-variant-numeric:tabular-nums}
main{max-width:1040px;padding:8px 20px 56px}
.top{background:var(--card);color:var(--ink);border-bottom:1px solid var(--line)}
.top .wrap{max-width:1040px;margin:0 auto;padding:14px 20px;display:flex;align-items:center;
gap:18px;flex-wrap:wrap}
.brand{display:flex;align-items:center;gap:10px;color:var(--ink);text-decoration:none;font-weight:700;
font-size:1.1rem;letter-spacing:-.01em}
.logo{display:grid;place-items:center;width:32px;height:32px;border-radius:9px;
background:var(--accent);color:var(--on);font-weight:800}
.top nav{margin-left:auto;display:flex;gap:6px;flex-wrap:wrap}
.top nav a{color:var(--mut);text-decoration:none;padding:6px 12px;border-radius:6px;font-size:.92rem;
transition:background .15s}
.top nav a:hover,.top nav a:focus-visible{background:var(--soft);color:var(--ink)}
.hero{padding:28px 0 4px}.hero h1{font-size:1.75rem;line-height:1.2;margin:0 0 8px;font-weight:600;letter-spacing:-.02em}
.lede{font-size:1.05rem;color:var(--mut);max-width:62ch;margin:0 0 12px}
.chips{display:flex;gap:8px;flex-wrap:wrap;margin:12px 0 4px}
.chip{background:var(--soft);color:var(--accent);border-radius:99px;padding:3px 12px;
font-size:.82rem;font-weight:600}
h2{font-size:1.2rem;margin:34px 0 12px;letter-spacing:-.2px}
.tile,.card{background:var(--card);border:1px solid var(--line);border-radius:10px;
padding:16px 18px;box-shadow:var(--shadow)}
.tile b{font-size:1.9rem;color:var(--accent);letter-spacing:-.5px}
textarea,input,select{width:100%;background:var(--card);color:var(--ink);border:1px solid var(--line);
border-radius:6px;padding:10px 12px;font:15px/1.5 system-ui,-apple-system,'Segoe UI',sans-serif;
transition:border-color .15s,box-shadow .15s}
textarea{font:13.5px/1.6 ui-monospace,'SF Mono',Consolas,monospace}
textarea:focus,input:focus,select:focus{outline:none;border-color:var(--accent);
box-shadow:0 0 0 4px color-mix(in srgb,var(--accent) 22%,transparent)}
label{display:block;font-weight:600;margin:16px 0 5px;font-size:.93rem}
input.drop{border:2px dashed var(--accent);padding:26px 10px;background:var(--soft)}
button{background:var(--accent);color:var(--on);border:0;
border-radius:6px;padding:11px 22px;font:600 .95rem system-ui,sans-serif;cursor:pointer;
margin:14px 10px 0 0;transition:opacity .12s,background .12s}
button:hover{opacity:.9}
button:focus-visible,a:focus-visible,summary:focus-visible{outline:3px solid
color-mix(in srgb,var(--accent) 45%,transparent);outline-offset:2px}
button:disabled{opacity:.55;cursor:wait;transform:none}
button.second{background:var(--card);color:var(--accent);border:1px solid var(--accent);
box-shadow:none}
tr.refused td{background:color-mix(in srgb,var(--bad) 9%,transparent)}
.big{font-size:1.15rem;font-weight:700}li{margin:5px 0}
fieldset{border:1px solid var(--line);border-radius:10px;padding:6px 20px 18px;margin:16px 0 0;
background:var(--card);box-shadow:var(--shadow)}
legend{font-weight:700;padding:0 8px;font-size:1.02rem}
.num{display:inline-grid;place-items:center;width:26px;height:26px;border-radius:50%;
background:var(--accent);color:var(--on);font-size:.8rem;font-weight:600;
margin-right:9px}
.opt{font-weight:500;font-size:.74rem;color:var(--mut);border:1px solid var(--line);
border-radius:99px;padding:1px 9px;margin-left:9px;vertical-align:middle}
.more{margin:16px 0 0}.more>summary{padding:12px 16px;background:var(--card);
border:1px solid var(--line);border-radius:10px;box-shadow:var(--shadow);color:var(--accent)}
.more[open]>summary{border-bottom-left-radius:0;border-bottom-right-radius:0}
.more>fieldset:first-of-type{margin-top:0;border-radius:0 0 10px 10px;box-shadow:none}
.actions{margin:20px 0 0;padding:6px 0}
.row{display:grid;grid-template-columns:minmax(150px,2fr) 3fr minmax(90px,auto);gap:10px;
align-items:center;margin:10px 0}.track{background:var(--line);border-radius:6px;height:16px}
.fill{background:var(--accent);height:16px;border-radius:4px}
.n{text-align:right}label.check{font-weight:400;display:flex;gap:9px;align-items:flex-start;
margin:9px 0}label.check input{width:auto;margin-top:5px}
.tag{background:color-mix(in srgb,currentColor 9%,transparent);border-color:transparent}
table{border-radius:10px;overflow:hidden}
th{font-size:.76rem;text-transform:uppercase;letter-spacing:.5px;color:var(--mut);
background:color-mix(in srgb,var(--soft) 70%,transparent)}
tr:hover td{background:color-mix(in srgb,var(--soft) 55%,transparent)}
details.card>summary{font-size:1rem}
.foot{margin-top:44px;padding-top:18px;border-top:1px solid var(--line);color:var(--mut);
font-size:.86rem}
.busy{display:none;position:fixed;inset:0;z-index:50;flex-direction:column;align-items:center;
justify-content:center;text-align:center;padding:24px;
background:color-mix(in srgb,var(--bg) 84%,transparent);backdrop-filter:blur(4px)}
.busy.on{display:flex}.busy p{max-width:44ch}
.spin{width:46px;height:46px;border-radius:50%;border:4px solid var(--line);
border-top-color:var(--accent);animation:sp .9s linear infinite;margin-bottom:16px}
@keyframes sp{to{transform:rotate(360deg)}}
@media (prefers-reduced-motion:reduce){*{animation:none!important;transition:none!important}}
@media (max-width:640px){.hero h1{font-size:1.4rem}.row{grid-template-columns:1fr}
fieldset{padding:4px 14px 14px}.top nav{margin-left:0}}
"""


def examples():
    try:
        topics = json.loads(EXAMPLES.read_text(encoding="utf-8"))["topics"]
        return {t["id"]: t for t in topics}
    except (OSError, ValueError, KeyError):
        return {}


CSS += """
:root{--field:#6b7685;--good:#0a6b46}
@media (prefers-color-scheme:dark){:root:not([data-theme=light]){--field:#8795a8;--good:#4cc38a}}
textarea,input,select{border-color:var(--field)}
::placeholder{color:var(--mut);opacity:1}
textarea:focus,input:focus,select:focus{border-color:var(--accent);outline:3px solid var(--accent);
outline-offset:2px;box-shadow:none}
button:focus-visible,a:focus-visible,summary:focus-visible{outline:3px solid var(--accent);
outline-offset:2px}
input[type=checkbox]{width:20px;height:20px;margin-top:3px}
summary{padding:6px 0}a{text-underline-offset:3px}
.tag.mut{color:var(--mut)}
.card.warn{border-left:5px solid var(--warn);font-size:1.02rem}
.card.caveat{border-left:5px solid var(--warn);background:color-mix(in srgb,var(--warn) 8%,var(--card))}
.tile.gap b{color:var(--mut);font-size:1.15rem;letter-spacing:0}
.pagehead{font-size:1.7rem;line-height:1.25;margin:26px 0 6px;letter-spacing:-.3px}
.busy:focus{outline:none}
@media (max-width:640px){
table.stack,table.stack tbody,table.stack tr,table.stack td{display:block;width:100%}
table.stack tr:first-child{display:none}
table.stack tr{border:1px solid var(--line);border-radius:12px;margin:10px 0;padding:6px 12px}
table.stack td{border:0;padding:6px 0}
table.stack td::before{content:attr(data-l);display:block;font-size:.72rem;
text-transform:uppercase;letter-spacing:.5px;color:var(--mut)}}
"""


GUIDE = (
    "<details class='card'><summary>New here? What to paste and what you get</summary><ul>"
    "<li>Paste an <b>Ovid MEDLINE search strategy</b>: the numbered list of search lines "
    "printed in a systematic review's appendix. A question in plain English will not work."
    "</li><li><b>Check the translation</b> shows, line by line, what would be sent to PubMed, "
    "and why any line is refused. Nothing leaves your computer.</li>"
    "<li><b>Known studies</b> are papers you already know belong in the review, given by "
    "their PubMed ID (the number after PMID on a PubMed page). The report says which the "
    "search misses and which line excludes them.</li>"
    "<li><b>Run the search</b>, then download the records for your screening tool.</li>"
    "<li>PubMed does not search quite like Ovid. Read the notes beside each line. This is "
    "an early test version: it does not replace a trained searcher.</li></ul></details>")


HEADER = ("<header class='top'><div class='wrap'><a class='brand' href='/'>"
          "<span class='logo' aria-hidden='true'>S</span>Synthesis Search</a><nav><a href='/'>Search</a>"
          "<a href='/who'>WHO trial registers</a><a href='/scoreboard'>Self-test</a>"
          "</nav></div></header>")
FOOT = ("<p class='foot'>Synthesis Search runs on this computer. Nothing you type is stored. "
        "Early test version: it does not replace a trained searcher.</p>")
SCRIPT = ("(function(){var b=document.getElementById('busy');if(!b)return;"
          "function all(f){var x=document.querySelectorAll('button');"
          "for(var i=0;i<x.length;i++)x[i].disabled=f}"
          "document.addEventListener('submit',function(e){var s=e.submitter,"
          "a=(s&&s.getAttribute('formaction'))||e.target.getAttribute('action');"
          "if(a==='/run'){b.classList.add('on');setTimeout(function(){all(true);"
          "var m=document.querySelector('main'),h=document.querySelector('header');"
          "if(m)m.inert=true;if(h)h.inert=true;b.focus()},0)}});"
          "window.addEventListener('pageshow',function(){b.classList.remove('on');all(false);"
          "var m=document.querySelector('main'),h=document.querySelector('header');"
          "if(m)m.inert=false;if(h)h.inert=false})})();")
SCRIPT_HASH = base64.b64encode(hashlib.sha256(SCRIPT.encode()).digest()).decode()


GUIDE_OPEN = GUIDE.replace("<details class='card'>", "<details class='card' open>", 1)


def who_chooser(exports, who, portal=("", "")):
    """The part of the form that adds WHO exports to the run. exports: [(value, label)]."""
    chosen = {who} if isinstance(who, str) else set(who or ())
    boxes = "".join(
        f"<label class='check'><input type='checkbox' name='who' value='{escape(value)}'"
        f"{' checked' if value in chosen else ''}>{escape(label)}</label>"
        for value, label in exports)
    inner = ("<p>Tick the exports whose trials are to join the list (several are combined; "
             f"repeated records kept once).</p>{boxes}" if exports else
             "<p class='mut'>No export is in your Downloads folder. <a href='/who'>How to make "
             "one</a>.</p>")
    inner += ictrp_view.DROP + ictrp_view.portal_fields(portal)
    return f"<fieldset><legend>WHO trial exports (optional)</legend>{inner}</fieldset>"


def page(body, strategy="", known="", terms=None, words="", form=True, counts=False,
         exports=(), who="", portal=("", ""), isrctn_on=None, ctis_on=None, refresh="",
         euctr_on=None, heading=""):
    links = []
    for name, topic in examples().items():
        links.append(f"<li><a href='/?example={escape(name)}'>{escape(topic['title'])}</a></li>")
    chooser = (f"<details class='card'><summary>Load an example strategy ({len(links)})</summary>"
               f"<ul>{''.join(links)}</ul></details>") if links else ""
    def value(name):
        return escape((terms or {}).get(name, ""))

    def tick(on):
        # A fresh form ticks none of the optional registers: ClinicalTrials.gov is always
        # searched, and ISRCTN, CTIS and the EU register recovered none of the papers PubMed
        # lacks in the 3 Dec 2026 coverage check (docs/embase-coverage-check-2026-12-03.md).
        return " checked" if on else ""

    maxlen = registry.MAX_FIELD
    trials = ("<fieldset><legend><span class='num'>3</span>Trial registers "
              "<span class='opt'>optional</span></legend>"
              "<p class='mut'>Type what you are looking for, as in PubMed: words (all must "
              "appear), &quot;exact phrases&quot;, and OR between alternatives. Leave it empty "
              "to search PubMed only.</p>"
              "<label for='other'>What to look for</label>"
              f"<input id='other' name='other' maxlength='{maxlen}' "
              "placeholder='sacubitril &quot;heart failure&quot; OR entresto' "
              f"value='{value('other')}'>"
              "<details><summary>Narrow by condition or treatment (optional)</summary>"
              "<label for='condition'>Condition or disease (words kept together as a "
              "phrase)</label>"
              f"<input id='condition' name='condition' maxlength='{maxlen}' "
              f"value='{value('condition')}'>"
              "<label for='intervention'>Intervention or treatment (words kept together as a "
              "phrase)</label>"
              f"<input id='intervention' name='intervention' maxlength='{maxlen}' "
              f"value='{value('intervention')}'></details>"
              "<p class='mut'>ClinicalTrials.gov is always searched when you type words. Tick "
              "the others to search them too (live from their public sites; nothing is "
              "stored):</p>"
              "<label class='check'><input type='checkbox' name='isrctn' value='1'"
              f"{tick(isrctn_on)}>ISRCTN</label>"
              "<label class='check'><input type='checkbox' name='ctis' value='1'"
              f"{tick(ctis_on)}>EU CTIS (EU trials under the 2022 rules; EMA does not document "
              "this search)</label>"
              "<label class='check'><input type='checkbox' name='euctr' value='1'"
              f"{tick(euctr_on)}>EU Clinical Trials Register (older EU trials; read from its "
              "search page)</label></fieldset>")
    pmc = ("<fieldset><legend>Europe PMC <span class='opt'>optional</span></legend>"
           "<label for='europepmc'>Words to search</label>"
           f"<input id='europepmc' name='europepmc' maxlength='{registry.MAX_FIELD}' "
           f"value='{escape(words)}'></fieldset>")
    more = (f"<details class='more'{' open' if (words or who) else ''}><summary>More sources "
            "(optional): Europe PMC and WHO files</summary>"
            f"{pmc}{who_chooser(exports, who, portal)}</details>")
    search = (f"<form method='post' action='/translate' enctype='multipart/form-data'>"
              "<fieldset><legend><span class='num'>1</span>Your Ovid MEDLINE strategy</legend>"
              "<p class='mut'>Paste the numbered search lines from the appendix of a published "
              "review (an <b>Ovid MEDLINE</b> strategy). A plain-English question will not work. "
              "No strategy yet? Open <b>Load an example strategy</b> above.</p>"
              "<label for='s'>Search strategy, one line per row</label>"
              f"<textarea id='s' name='strategy' rows='12' spellcheck='false' "
              f"placeholder='exp Asthma/\nasthma*.ti,ab.\n1 or 2'>\n{escape(strategy)}</textarea>"
              "</fieldset>"
              "<fieldset><legend><span class='num'>2</span>Studies you know are relevant "
              "<span class='opt'>optional</span></legend>"
              "<label for='k'>PubMed IDs (PMID: the number on a paper's PubMed page), one "
              "per row. They show which known papers your search misses.</label>"
              f"<textarea id='k' name='known' rows='4'>\n{escape(known)}</textarea></fieldset>"
              f"{trials}{more}"
              "<div class='actions'><label class='check'><input type='checkbox' name='counts' "
              f"value='1'{' checked' if counts else ''}>Count the records for every line, to "
              "compare with Ovid (one more request per line; slower)</label>"
              "<button formaction='/run'>Run the search</button>"
              "<button class='second' formaction='/translate#translation'>Check the translation"
              "</button><noscript><p class='mut'>A search takes about half a minute; the page "
              "looks unchanged while it works.</p></noscript>"
              "<p class='mut'>Checking happens on this computer. Running sends the strategy "
              "and the trial numbers it finds to NCBI (PubMed); the words for the trial "
              "registers to ClinicalTrials.gov and to each register ticked above; and the "
              "Europe PMC words to Europe PMC. Nothing is stored. It takes about half a "
              "minute.</p></div></form>") if form else ""
    hero = ("<section class='hero'><h1>Search PubMed and the trial registers in one place</h1>"
            "<p class='lede'>Paste an Ovid MEDLINE strategy to run it on PubMed, and look for "
            "the same topic in ClinicalTrials.gov, ISRCTN and the EU registers. Free, with no "
            "Embase and no paid sources.</p>"
            "<div class='chips'><span class='chip'>PubMed</span>"
            "<span class='chip'>ClinicalTrials.gov</span><span class='chip'>ISRCTN</span>"
            "<span class='chip'>EU CTIS</span><span class='chip'>EU Clinical Trials Register"
            "</span><span class='chip'>Europe PMC</span><span class='chip'>WHO ICTRP files"
            "</span></div><p class='mut'>Early test version: not yet reliable for every "
            f"strategy.</p></section>{GUIDE_OPEN}{chooser}") if (form and not body) else (
        f"<h1 class='pagehead'>{escape(heading or 'Translation and checks')}</h1>{chooser}"
        if form else f"<h1 class='pagehead'>{escape(heading or 'Synthesis Search')}</h1>")
    busy = ("<div class='busy' id='busy' role='alertdialog' aria-label='Searching' tabindex='-1'><div class='spin'>"
            "</div><p><b>Searching&hellip;</b></p><p class='mut'>PubMed and the registers are "
            "asked politely, one request at a time, so this takes about half a minute. Keep "
            "this tab open.</p><p><a href='/'>Cancel</a></p></div>")
    body = body.replace("<th>", "<th scope='col'>")
    return ("<!doctype html><html lang='en'><head><meta charset='utf-8'>"
            "<meta name='viewport' content='width=device-width,initial-scale=1'>"
            f"{refresh}"
            "<meta http-equiv='Content-Security-Policy' content=\"default-src 'none'; "
            f"style-src 'unsafe-inline'; script-src 'sha256-{SCRIPT_HASH}'; "
            "form-action 'self'\">"
            f"<title>Synthesis Search</title><style>{CSS}</style></head><body>"
            f"{HEADER}<main>{hero}{search}{body}{FOOT}</main>"
            f"{busy}<script>{SCRIPT}</script></body></html>")


def problem(message):
    return f"<div class='card bad'><p class='big'>Could not do that</p><p>{escape(message)}</p></div>"


def _combines(node):
    """Does this line only join earlier lines (and dates)?"""
    return all(isinstance(n, (ovid.Ref, ovid.Bool, ovid.Not, ovid.Dates, ovid.UnsupportedLimit))
               for n in ovid._walk(node))


def translation(raw):
    """Line by line: translated, translated with a difference, or refused."""
    lines = ovid.parse(raw)
    rows = []
    for line in lines:
        compiler = pubmed.Compiler(lines)
        try:
            query, why = compiler.query(line=line.number), ""
        except pubmed.Untranslatable as error:
            query, why = "", str(error)
        notes = [n for n in compiler.notes if n.line == line.number]
        rows.append({"number": line.number, "text": raw[line.number - 1], "query": query,
                     "refused": why, "notes": notes,
                     "combines": not line.error and _combines(line.node),
                     "heading": not line.error and any(
                         isinstance(n, ovid.Heading) for n in ovid._walk(line.node))})
    # Some things are only left out once lines are joined, above all inside NOT.
    joined = pubmed.Compiler(lines)
    try:
        joined.query(line=len(lines))
    except pubmed.Untranslatable:
        return rows
    for note in joined.notes:
        if 1 <= note.line <= len(rows) and note not in rows[note.line - 1]["notes"]:
            rows[note.line - 1]["notes"].append(note)
    return rows


def left_out(rows):
    """(line, text) for everything written that is not searched, or may lose records."""
    return [(r["number"], n.text) for r in rows for n in r["notes"]
            if n.dropped or n.effect == "may lose records"]


def _left_out_list(items):
    shown = "".join(f"<li>line {number}: {report._short(text)}</li>"
                    for number, text in items[:LISTED])
    more = (f"<li>and {len(items) - LISTED} more, shown beside the lines</li>"
            if len(items) > LISTED else "")
    return f"<ul>{shown}{more}</ul>"


def left_out_card(rows):
    """For the top of a results page: empty if the strategy is searched whole."""
    items = left_out(rows)
    if not items or not rows[-1]["query"]:
        return ""
    return ("<div class='card'><p class='big bad'>Searched, but not as it is written</p>"
            f"{_left_out_list(items)}</div>")


def counts_note(count, notes=0, headers=0):
    """What was taken out of the pasted text before it was read."""
    said = []
    if headers:
        said.append(f"{headers} header line(s) above line 1 were left out.")
    if count:
        said.append(f"A result count was removed from the end of all {count} lines.")
    if notes:
        said.append(f"{notes} line(s) holding only a note in square brackets were left out.")
    return "".join(f"<div class='card'><p class='warn'>{s}</p></div>" for s in said)


ROUTINE = ("title/abstract fields searched", "Ovid keyword fields",
           "PubMed [sh] also includes",
           "searched as author and corporate author",
           "searched as registry number", "exploded subheading", "wildcard before the word",
           "is a publication type in PubMed", "is the check tag")


def _weight(note):
    """3: part of what was written is not searched; 2: wider or different in a way worth
    reading; 1: the usual difference between Ovid and PubMed."""
    if note.dropped or note.effect == "may lose records":
        return 3
    return 1 if any(k in note.text for k in ROUTINE) else 2


NO_FIELD = ("No Ovid field label: searched everywhere in PubMed ([all]). Ovid lines end in a "
            "field such as .ti,ab. or /; is this an Ovid line?")


def _unlabelled(row):
    return (not row["refused"] and not row["combines"]
            and not re.search(r"[./]|\blimit\b|\buse\b", row["text"], re.IGNORECASE))


def translation_view(raw):
    rows = translation(raw)
    final = rows[-1]
    faults = lint.lint(raw)
    unused = lint.unused(faults)
    missing = left_out(rows)
    bare = [r["number"] for r in rows if _unlabelled(r)]
    if final["query"] and unused:
        head = ("<p class='big bad'>Only part of this strategy would be searched</p>"
                "<p>The last line never uses line(s) "
                f"{', '.join(map(str, unused))}.</p>"
                f"{_left_out_list(missing) if missing else ''}")
    elif final["query"] and missing:
        head = ("<p class='big bad'>Searchable, but not as it is written</p>"
                f"{_left_out_list(missing)}")
    elif final["query"] and bare:
        head = ("<p class='big warn'>Searchable, but check line(s) "
                f"{', '.join(map(str, bare))}</p>"
                f"<p>{escape(NO_FIELD)}</p>")
    elif final["query"] and lint.joins(faults):
        head = ("<p class='big warn'>Searchable, but check line(s) "
                f"{', '.join(str(f['line']) for f in lint.joins(faults))}</p>")
    elif final["query"]:
        head = "<p class='big good'>The strategy can be searched</p>"
    else:
        head = ("<p class='big bad'>The strategy cannot be searched yet</p>"
                f"<p>{escape(final['refused'])}</p>"
                "<p class='mut'>A line that is not understood stops the search. Ovid lines look "
                "like <code>exp Heart Failure/</code> or <code>sacubitril.ti,ab.</code>; "
                "load an example above to see a whole strategy.</p>")
    if final["query"]:
        head += "".join(f"<p class='warn'>Line {f['line']} {escape(f['message'])}.</p>"
                        for f in lint.joins(faults))
    classes = {0: 0, 1: 0, 2: 0, 3: 0, "refused": 0}
    read_first = []
    for r in rows:
        if r["refused"]:
            classes["refused"] += 1
            read_first.append(r["number"])
            continue
        w = max([_weight(n) for n in r["notes"]] + ([2] if _unlabelled(r) else []) + [0])
        classes[w] += 1
        if w >= 2:
            read_first.append(r["number"])
    summary = (f"<p class='mut'>{len(rows)} lines: {classes[0]} translated exactly, "
               f"{classes[1]} with the usual PubMed differences, {classes[2]} wider or different "
               f"than Ovid, {classes[3]} with a part not searched, {classes['refused']} refused."
               + (f" Read these first: line(s) {', '.join(map(str, read_first[:30]))}"
                  f"{' and more' if len(read_first) > 30 else ''}." if read_first else "")
               + "</p>")
    out = [f"<h2 id='translation'>Translation</h2><div class='card'>{head}{summary}</div>",
           "<div class='card scroll'><table class='stack'><tr><th>Line</th><th>Ovid</th>"
           "<th>In PubMed</th></tr>"]
    for r in rows:
        if r["refused"]:
            cell = f"<span class='tag bad'>Refused</span><p class='bad'>{escape(r['refused'])}</p>"
        else:
            weight = max([_weight(n) for n in r["notes"]] + [0])
            if _unlabelled(r):
                weight = max(weight, 2)
            limit_dropped = any(n.dropped and n.text.startswith("limit not translated")
                                for n in r["notes"])
            tone, label = {0: ("good", "Translated"),
                           1: ("mut", "Translated (usual PubMed difference)"),
                           2: ("warn", "Translated, wider or different than Ovid"),
                           3: ("bad", "Limit NOT applied" if limit_dropped
                               else "Part of this line is not searched")}[weight]
            cell = f"<span class='tag {tone}'>{label}</span>"
            if r["combines"]:
                cell += "<p class='mut'>Joins earlier lines</p>"
            elif len(r["query"]) <= 220:
                cell += f"<p><code>{escape(r['query'])}</code></p>"
            else:
                cell += (f"<details><summary>Show query</summary><code>{escape(r['query'])}"
                         "</code></details>")
            if r["heading"]:
                cell += ("<p class='warn'>Subject heading: whether PubMed recognises it is "
                         "checked only when you run the search.</p>")
            if _unlabelled(r):
                cell += f"<p class='warn'>{escape(NO_FIELD)}</p>"
            usual = [n for n in r["notes"] if _weight(n) == 1]
            cell += "".join(f"<p class='{'bad' if _weight(n) == 3 else 'warn'}'>"
                            f"{escape(n.effect)}: {report._short(n.text)}</p>"
                            for n in r["notes"] if _weight(n) > 1)
            if usual:
                cell += (f"<details><summary class='mut'>{len(usual)} usual PubMed "
                         f"difference{'' if len(usual) == 1 else 's'}</summary>"
                         + "".join(f"<p class='mut'>{escape(n.effect)}: {report._short(n.text)}</p>"
                                   for n in usual) + "</details>")
        out.append(f"<tr{' class=refused' if r['refused'] else ''}><td data-l='Line'>{r['number']}"
                   f"</td><td data-l='Ovid'><code>{report._short(r['text'])}</code></td>"
                   f"<td data-l='In PubMed'>{cell}</td></tr>")
    out.append("</table></div>")
    if faults:
        out.append("<h2>Strategy faults</h2><div class='card'>" + "".join(
            f"<p><span class='tag {'bad' if f['level'] == 'error' else 'warn'}'>"
            f"{escape(f['level'])}</span> line {f['line']}: {escape(f['message'])}</p>"
            for f in faults) + "</div>")
    if final["query"]:
        query = final["query"]
        link = (f"<p><a href='https://pubmed.ncbi.nlm.nih.gov/?term={escape(quote_plus(query))}' "
                "rel='noopener noreferrer'>Open this query in PubMed</a></p>"
                if len(query) <= LINK_LIMIT else "")
        record = translation_record(raw, rows)
        keep = downloads.link("Download the translation record (text)", record.encode("utf-8"),
                              f"synthesis-search-translation-{dt.date.today().isoformat()}.txt",
                              "text/plain;charset=utf-8")
        out.append("<details class='card'><summary>The whole PubMed query</summary>"
                   f"<p><code>{escape(query)}</code></p></details>{link}"
                   "<div class='card'><h3>To keep with your review</h3>"
                   f"<p>{keep}</p><p class='mut'>It holds your Ovid lines, the PubMed query, "
                   "every difference listed above, and a paragraph for the search section of "
                   "a report (PRISMA-S item 8). Select all in the box to copy.</p>"
                   f"<textarea readonly rows='8' aria-label='Translation record' "
                   f"style='width:100%'>{escape(record)}</textarea></div>"
                   "<p class='mut'>Running the search also asks NCBI's MeSH database about some "
                   "headings, which can add terms to this query.</p>")
    return "".join(out)


def translation_record(raw, rows):
    """Plain text to keep: Ovid lines, the PubMed query, the differences, a methods paragraph.

    It says only what is known here: nothing was run, so no record count is claimed."""
    final = rows[-1]
    today = dt.date.today().isoformat()
    out = ["Synthesis Search translation record", f"Date: {today}", "", "Ovid MEDLINE lines as pasted:"]
    out += [f"{r['number']}. {r['text']}" for r in rows]
    out += ["", "PubMed query (last line):", final["query"], "", "Differences from Ovid:"]
    notes = [(r["number"], n) for r in rows for n in r["notes"]]
    out += [f"line {number} [{n.effect}{'; NOT SEARCHED' if n.dropped else ''}]: {n.text}"
            for number, n in notes] or ["none recorded"]
    omitted = [number for number, n in notes if n.dropped]
    paragraph = (
        f"An Ovid MEDLINE strategy of {len(rows)} lines was translated to PubMed syntax by "
        f"Synthesis Search on {today}; each line was translated on its own and the translation is not "
        "identical to the Ovid search, because PubMed has no equivalent of some Ovid "
        "features (for example, Ovid's multi-purpose field and its subject-heading "
        "explosion). "
        + (f"Parts of line(s) {', '.join(map(str, sorted(set(omitted))))} could not be "
           "expressed and were left out. " if omitted else "")
        + "The full PubMed query and each difference are recorded above. The search was "
        "not run when this record was made: record the date you run it, the database "
        "(PubMed, via the NCBI interface) and the number of records found.")
    out += ["", "Paragraph for the methods (PRISMA-S item 8, search strategies):", paragraph, ""]
    return "\n".join(out)


def register_preview(terms, isrctn_on=False, ctis_on=False, euctr_on=False):
    """What each ticked register would be sent for the words typed, before anything runs.
    Built by the same functions the searches use."""
    terms = terms or {}
    boxes = [(terms.get(k) or "").strip() for k in ("condition", "intervention", "other")]
    if not any(boxes):
        return ""
    rows = []
    try:
        rows.append(("ClinicalTrials.gov", " | ".join(
            f"{k}: {v}" for k, v in zip(("condition", "intervention", "other"), boxes) if v)))
        if isrctn_on:
            rows.append(("ISRCTN", isrctn.query_text(*boxes)))
        if euctr_on:
            rows.append(("EU Clinical Trials Register", euctr.query_text(*boxes)))
        if ctis_on:
            found = ctis.criteria(*boxes)
            found = found if isinstance(found, list) else [found]
            rows.append(("EU CTIS", " | ".join(
                ", ".join(f"{k}={v}" for k, v in one.items()) for one in found)))
    except ValueError as error:
        return (f"<div class='card'><p class='warn'>These words cannot be sent to the "
                f"registers: {escape(str(error))}</p></div>")
    items = "".join(f"<li><b>{escape(name)}</b>: <code>{escape(text)}</code></li>"
                    for name, text in rows)
    return ("<details class='card' open><summary>What each register would be sent</summary>"
            f"<ul>{items}</ul><p class='mut'>An OR is run as separate searches (shown with "
            "&ldquo;|&rdquo; between them) whose trials are joined. PubMed is sent the query "
            "above.</p></details>")


def records_view(client, result):
    """The first records PubMed returns, so there is something to read."""
    try:
        total, ids = client.search(result["query"], retmax=SHOWN)
        details = client.describe(ids)
    except eutils.PubMedError as error:
        return f"<p class='warn'>The records could not be listed: {escape(str(error))}</p>"
    items = "".join(
        f"<li>{escape(details.get(p, {}).get('title') or 'Title unavailable')} "
        f"<span class='mut'>{escape(details.get(p, {}).get('year', ''))}</span> "
        f"{report._link(p)}</li>" for p in ids)
    query = result["query"]
    everything = (f"<p><a href='https://pubmed.ncbi.nlm.nih.gov/?term={escape(quote_plus(query))}'"
                  " rel='noopener noreferrer'>See all of them in PubMed</a></p>"
                  if len(query) <= LINK_LIMIT else "")
    return (f"<h2>Records found</h2><div class='card'><p class='mut'>{len(ids)} of {total:,}, in "
            f"the order PubMed returns them.</p>{everything}<ol>{items}</ol></div>")


def download_card(typed, records):
    """Buttons that save every record, or why that cannot be done."""
    if not records:
        return ""
    if records > export.MOST:
        return (f"<div class='card'><b>Download</b><p class='warn'>{records:,} records is more "
                f"than the {export.MOST:,} PubMed hands out for one search. Narrow the search, "
                "or split it by date and download each part.</p></div>")
    return ("<form class='card' method='post' action='/export'>"
            "<b>Take the records to your screening tool</b>"
            f"<textarea name='strategy' hidden>\n{escape(typed)}</textarea>"
            "<p><button name='format' value='nbib'>Download all records (PubMed .nbib)</button> "
            "<button name='format' value='pmids'>PubMed IDs only (.txt)</button></p>"
            "<p class='mut'>PubMed records only. The search is run again for the download, so "
            "the number can differ if PubMed has changed. All records are saved, or none.</p>"
            "</form>")


def edit_form(typed, known, terms, words, counts, who=(), portal=("", ""), isrctn_on=False,
              ctis_on=False, euctr_on=False):
    """A way back to the search form with everything still in it."""
    who = [who] if isinstance(who, str) else list(who or ())
    kept = [("strategy", typed), ("known", "\n".join(known)), ("europepmc", words)]
    kept += [("who", value) for value in who]
    kept += [("who_terms", portal[0]), ("who_date", portal[1]),
             ("isrctn", "1" if isrctn_on else ""), ("ctis", "1" if ctis_on else ""),
             ("euctr", "1" if euctr_on else "")]
    kept += list((terms or {}).items()) + [("counts", "1" if counts else "")]
    fields = "".join(f"<textarea name='{escape(name)}' hidden>\n{escape(value)}</textarea>"
                     for name, value in kept if value)
    return (f"<form method='post' action='/translate'>{fields}<p><button>Change this search"
            "</button> <a href='/'>Start a new search</a></p></form>")


class Once:
    """A registry client that sends one search once and keeps the answer or the failure.
    One call at a time, so a search started early and a later request for the same answer
    never send it twice."""

    def __init__(self, client):
        self.client, self.kept = client, {}
        self.lock = threading.Lock()

    def search(self, **terms):
        name = tuple(sorted(terms.items()))
        with self.lock:
            if name not in self.kept:
                try:
                    self.kept[name] = (self.client.search(**terms), None)
                except (registry.RegistryError, ValueError) as error:
                    self.kept[name] = (None, error)
            found, error = self.kept[name]
        if error:
            raise error
        return found


class Ahead:
    """Starts one register search the moment a run begins, so the registers are asked while
    PubMed is being read instead of one after the other. Each register is still asked one
    request at a time with its own pause; the answer or the failure is kept and given back
    when the run asks for it."""

    def __init__(self, client, terms):
        self.terms, self.found, self.error = dict(terms), None, None
        self.client, self.asked = client, False
        try:
            self.thread = threading.Thread(target=self._go, daemon=True)
            self.thread.start()
        except RuntimeError:  # no threads here (a page in a browser): ask when it is wanted
            self.thread = None

    def _go(self):
        self.asked = True
        try:
            self.found = self.client.search(**self.terms)
        except Exception as error:  # given back, in the run's own thread, when it is asked for
            self.error = error

    def search(self, **terms):
        if self.thread is not None:
            self.thread.join()
        elif not self.asked:
            self._go()
        if terms != self.terms:
            raise ValueError("this search was started with other words")
        if self.error is not None:
            raise self.error
        return self.found


def run_view(raw, known, client, terms=None, registry_client=None, words="", other=None,
             typed=None, line_counts=False, who=None, who_value=(), note="",
             isrctn_client=None, portal=("", ""), ctis_client=None, euctr_client=None):
    """The results page. who: (names, parsed export) of WHO files to add to one list of
    trials; isrctn_client: also search ISRCTN with the same boxes."""
    # typed is the text as pasted, kept for editing and download.
    asked = terms if terms and any(v.strip() for v in terms.values()) else None
    keep = {}
    if asked:
        registry_client = Once(registry_client)  # both trial lists use one search
        Ahead(registry_client, asked)  # the registers are asked while PubMed is read
        isrctn_client = Ahead(isrctn_client, asked) if isrctn_client else None
        ctis_client = Ahead(ctis_client, asked) if ctis_client else None
        euctr_client = Ahead(euctr_client, asked) if euctr_client else None
    result = xray.xray(raw, known, client, title="Results for your search",
                       line_counts=line_counts)
    listed = records_view(client, result)
    limit = xray.date_limit(ovid.parse(raw))
    if words.strip():
        listed = europepmc_view.section(client, result["query"], words.strip(), other, limit) + listed
    if asked:
        listed = studies_view.section(client, result["query"], asked, registry_client, limit) + listed
    live = isrctn_client or ctis_client or euctr_client
    if live and not asked:
        listed = ("<p class='card warn'><b>The live registers were not searched.</b> Give at "
                  "least one word in the boxes above.</p>") + listed
    if who or (live and asked):
        name, export_ = who if who else ("", None)
        listed = merge.section(client, result["query"], name, export_, asked, registry_client,
                               limit, keep=keep,
                               isrctn_client=isrctn_client if asked else None,
                               ctis_client=ctis_client if asked else None,
                               euctr_client=euctr_client if asked else None) + listed
    result["requests"] = client.used  # the receipt counts the listing and linking too
    html = report.render(result)
    # The same look and header as every other page (the report module's own page stays plain).
    html = html.replace(f"<style>{report.CSS}</style></head><body><main>",
                        f"<style>{CSS}</style></head><body>{HEADER}<main>", 1)
    html = html.replace("</main></body></html>", f"{FOOT}</main></body></html>", 1)
    typed = "\n".join(raw) if typed is None else typed
    found = next((f for f, _ in getattr(registry_client, "kept", {}).values() if f), None)
    receipt_html = receipt.card(receipt.build(
        search=result, ctgov=found, who=who, trials=keep.get("trials"), words=words,
        ctgov_error=keep.get("ctgov_error", ""), asked=bool(asked),
        isrctn=keep.get("isrctn"), isrctn_error=keep.get("isrctn_error", ""),
        isrctn_asked=bool(isrctn_client and asked), portal=portal,
        ctis=keep.get("ctis"), ctis_error=keep.get("ctis_error", ""),
        ctis_asked=bool(ctis_client and asked), euctr=keep.get("euctr"),
        euctr_error=keep.get("euctr_error", ""), euctr_asked=bool(euctr_client and asked)))
    back = note + edit_form(typed, known, terms, words, line_counts, who_value, portal,
                            bool(isrctn_client), bool(ctis_client), bool(euctr_client))
    back += counts_note(inputs.counts_removed(typed), inputs.notes_removed(typed),
                        inputs.headers_removed(typed))
    back += left_out_card(translation(raw))
    listed = download_card(typed, result["records"]) + listed
    # The caveats come straight after the numbers; the long lists follow them; the receipt,
    # a technical record, comes last.
    html = html.replace("<main>", f"<main>{back}", 1)
    marks = [i for i in (html.find(h) for h in ("<h2>Terms PubMed does not recognise</h2>",
                                                "<h2>Records for each line</h2>",
                                                "<h2>Why studies were missed</h2>")) if i >= 0]
    if marks:
        at = min(marks)
        html = html[:at] + listed + html[at:]
    else:
        html = html.replace("<h2>How much these numbers can bear</h2>",
                            f"{listed}<h2>How much these numbers can bear</h2>", 1)
    return html.replace(FOOT, "<details class='card'><summary>Technical record (receipt)"
                              f"</summary>{receipt_html}</details>{FOOT}", 1)


class Reply:
    """What a page request produced. The HTTP handler writes it to a connection; the build
    that runs in a browser shows it. kind is "html" or "file" (a download called name)."""

    def __init__(self, body, status=200, kind="html", name=""):
        self.body, self.status, self.kind, self.name = body, status, kind, name


class Pages:
    """Every page of the tool as plain functions of the request: no sockets and no HTTP
    server, so the same code serves the local server and a page that runs in a browser.
    state holds the search clients, the held WHO files and the locks (Server has them)."""

    def __init__(self, state):
        self.state = state

    def _send(self, html, status=200):
        return Reply(html, status)

    def _send_file(self, text, name):
        return Reply(text, 200, "file", name)

    def _download(self, raw, form):
        """The file of records for a strategy: its name holds only a date and a count."""
        if not self.state.busy.acquire(blocking=False):
            raise ValueError("another search is still running; try again when it has finished")
        try:
            text, count = export.export(self.state.client(), raw, form)
        finally:
            self.state.busy.release()
        today = dt.date.today().isoformat()
        return self._send_file(text, f"synthesis-search-pubmed-{today}-{count}-records.{export.FORMATS[form]}")

    def _exports(self):
        """[(value, label)]: exports in Downloads, newest first, then files dropped here."""
        out = []
        for p in ictrp_view.files(self.state.downloads):
            try:
                saved = dt.datetime.fromtimestamp(p.stat().st_mtime).strftime("%Y-%m-%d %H:%M")
            except OSError:
                continue
            out.append((p.name, f"{p.name} (saved {saved})"))
        with self.state.lock:
            held = list(reversed(self.state.uploads.items()))
        return out + [(f"upload:{sha}", f"{name} (dropped here)") for sha, (name, _) in held]

    def _export(self, value):
        """(name, parsed export). Only a file that is in the list may be named."""
        if value.startswith("upload:"):
            with self.state.lock:
                held = self.state.uploads.get(value[len("upload:"):])
            if held is None:
                raise ValueError("that file is no longer held here: drop it again")
            return held
        path = next((p for p in ictrp_view.files(self.state.downloads) if p.name == value), None)
        if path is None:
            raise ValueError("that export is no longer in your Downloads folder")
        if path.stat().st_size > ictrp.MAX_BYTES:
            raise ValueError("the file is too large to be an ICTRP export")
        return path.name, ictrp.parse(path.read_bytes())

    def _combined(self, values):
        """(names, one export) from the chosen files, or None if none was chosen."""
        values = [v for v in dict.fromkeys(values) if v]
        if not values:
            return None
        named = [self._export(value) for value in values]
        return ", ".join(n for n, _ in named)[:300], ictrp.combine(named)

    def _who(self, form, problem_text="", note=""):
        """Show the chosen exports, combined."""
        try:
            if problem_text:
                raise ValueError(problem_text)
            chosen = self._combined(form.get("who") or form.get("file") or [])
            if chosen is None:
                raise ValueError("choose an export, or drop one on the box")
            name, found = chosen
            link = form.get("link", [""])[0] == "1"
            portal = (form.get("who_terms", [""])[0].strip()[:300],
                      form.get("who_date", [""])[0].strip()[:40])
            if link and not self.state.busy.acquire(blocking=False):
                raise ValueError("another search is still running; try again when it has finished")
            try:
                body = ictrp_view.results(found, name, self.state.client() if link else None,
                                          portal)
            finally:
                if link:
                    self.state.busy.release()
        except (ValueError, OSError) as error:
            body = problem(str(error)) + ictrp_view.start(self._exports(),
                                                          self.state.downloads)
        return self._send(page(note + body, form=False, heading="WHO trial registers"))

    def _capture(self, query):
        """The one-button WHO capture: wait for the file the person saves, then carry on."""
        link = query.get("link", [""])[0] == "1"
        words = query.get("words", [""])[0].strip()[:300]
        keep = [k for k in query.get("keep", []) if re.fullmatch(r"upload:[0-9a-f]{64}", k)][:8]
        if not query.get("go") and not query.get("since"):
            return self._send(page(ictrp_view.capture_start(words, True), form=False))
        now = time.time()
        try:
            since = float(query.get("since", [now])[0])
            if not math.isfinite(since) or since > now + 5:
                raise ValueError
        except ValueError:
            return self._send(page(problem("that capture link is not valid"), form=False), 400)
        # A link cannot reach back further than one capture lasts, so it cannot pick up an old file.
        since = max(since, now - (ictrp_view.CAPTURE_MINUTES * 60 + 120))
        waited = now - since
        arrived = []
        for p in ictrp_view.files(self.state.downloads):
            try:
                if p.stat().st_mtime >= since - 1:
                    arrived.append(p)
            except OSError:
                continue
        if not arrived:
            left = max(0, ictrp_view.CAPTURE_MINUTES - int(waited // 60))
            if left == 0:
                return self._send(page(
                    problem("no new export arrived in " + str(ictrp_view.CAPTURE_MINUTES)
                            + " minutes. If you saved it somewhere else or later, use the files "
                            "on the WHO trial registers page (you can drop a file there). "
                            "Otherwise start again.")
                    + ictrp_view.capture_start(words, link) + "<p><a href='/who'>Use files "
                    "already saved, or drop one</a></p>", form=False))
            params = [("since", f"{since:.3f}"), ("words", words)] + [("keep", k) for k in keep]
            if link:
                params.append(("link", "1"))
            qs = "&".join(f"{k}={quote_plus(v)}" for k, v in params)
            refresh = f"<meta http-equiv='refresh' content='4;url=/who/capture?{qs}'>"
            return self._send(page(ictrp_view.capture_waiting(
                f"/who/capture?{qs}", words, left, len(keep), self.state.downloads),
                form=False, refresh=refresh))
        try:
            values, read = list(keep), []
            for path in arrived[:4]:  # every export saved since Start, newest first
                name, found = self._export(path.name)
                self.state.hold(found["sha256"], name, found)
                values.append(f"upload:{found['sha256']}")
                read.append(name)
            values = list(dict.fromkeys(values))
            combined = self._combined(values)
            body = ""
            if link and not self.state.busy.acquire(blocking=False):
                raise ValueError("another search is still running; try again when it has finished")
            try:
                body = ictrp_view.results(
                    combined[1], combined[0], self.state.client() if link else None,
                    (words, dt.date.today().isoformat()))
            finally:
                if link:
                    self.state.busy.release()
            body = (f"<p class='mut'>Read {len(read)} new file(s): "
                    f"{escape(', '.join(n[:60] for n in read))}.</p>" if len(read) > 1 else "") + body
            qs = "&".join(["go=1", f"words={quote_plus(words)}"]
                          + [f"keep={quote_plus(v)}" for v in values] + (["link=1"] if link else []))
            body += (f"<form method='get' action='/who/capture'><input type='hidden' name='go' "
                     f"value='1'><input type='hidden' name='words' value='{escape(words)}'>"
                     + "".join(f"<input type='hidden' name='keep' value='{escape(v)}'>"
                               for v in values)
                     + ("<input type='hidden' name='link' value='1'>" if link else "")
                     + "<p><button>Add another WHO search to these</button> "
                     "<a href='/'>Use these trials in a search</a></p></form>")
        except (ValueError, OSError) as error:
            body = problem(str(error)) + ictrp_view.capture_start(words, link)
        return self._send(page(body, form=False))

    def get(self, path, query, site=None):
        """A page. query is parse_qs's {name: [values]}; site is the Sec-Fetch-Site header."""
        if path == "/scoreboard":
            return self._send(page(scoreboard_view.render(SCOREBOARD)
                                   + coverage_view.render(COVERAGE)
                                   + coverage_view.gaps(GAPS), form=False,
                                   heading="How well does it work? A self-test"))
        if path == "/who/capture":
            # A page on another site may not start a capture, which reads a file and can call NCBI.
            if site not in (None, "same-origin", "none"):
                return self._send(page(problem("this address is not allowed")), 403)
            return self._capture(query)
        if path == "/who":
            return self._send(page(ictrp_view.start(self._exports(), self.state.downloads),
                                   form=False, heading="WHO trial registers"))
        if path != "/":
            return self._send(page(problem("there is no such page")), 404)
        wanted = query.get("example", [""])[0]
        topic = examples().get(wanted)
        if not topic:
            return self._send(page("", exports=self._exports()))
        return self._send(page("", "\n".join(topic["query_lines"]), "\n".join(topic["included"]),
                               exports=self._exports()))

    def post(self, path, read_body, big=False):
        """A form. read_body() gives (fields, dropped files) or raises OverflowError or
        forms.FormError; big says the body may hold a large file (one is read at a time)."""
        if path not in ("/translate", "/run", "/export", "/who"):
            return self._send(page(problem("there is no such page")), 404)
        if big and not self.state.gate.acquire(blocking=False):
            return self._send(page(problem("another file is still being read; try again in a "
                                           "moment")), 503)
        try:
            form, dropped = read_body()
            bad, note = "", ""
            ticked = [w for w in form.get("who", []) if w]
            for name, data in dropped:
                try:  # checked before anything is kept; only the parsed trials are held
                    parsed = ictrp.parse(data)
                except ictrp.IctrpError as error:
                    bad = f"{name[:80]}: {error}"
                    break
                self.state.hold(parsed["sha256"], name, parsed)
                ticked.append(f"upload:{parsed['sha256']}")
            form["who"] = list(dict.fromkeys(ticked))
        except OverflowError:
            return self._send(page(problem("the text or file sent is missing or too long: an "
                                           "export can be up to "
                                           f"{ictrp.MAX_BYTES // 1_000_000} MB")), 413)
        except forms.FormError as error:
            return self._send(page(problem(str(error))), 400)
        finally:
            if big:
                self.state.gate.release()
        if path == "/who":
            return self._who(form, bad, note)
        strategy = form.get("strategy", [""])[0]
        known = form.get("known", [""])[0]
        terms = {name: form.get(name, [""])[0].strip("\r\n") for name, _ in REGISTRY_FIELDS}

        words = form.get("europepmc", [""])[0].strip("\r\n")[:registry.MAX_FIELD]

        counts = form.get("counts", [""])[0] == "1"

        who = form.get("who", [])
        portal = (form.get("who_terms", [""])[0].strip()[:300],
                  form.get("who_date", [""])[0].strip()[:40])
        want_isrctn = form.get("isrctn", [""])[0] == "1"
        want_ctis = form.get("ctis", [""])[0] == "1"
        want_euctr = form.get("euctr", [""])[0] == "1"

        def shown(body, status=200):
            return self._send(page(body, strategy, known, terms, words, counts=counts,
                            exports=self._exports(), who=who, portal=portal,
                            isrctn_on=want_isrctn, ctis_on=want_ctis,
                            euctr_on=want_euctr), status)

        def checked(lines):
            return (counts_note(inputs.counts_removed(strategy),
                                inputs.notes_removed(strategy),
                                inputs.headers_removed(strategy)) + translation_view(lines)
                    + register_preview(terms, want_isrctn, want_ctis, want_euctr))

        try:
            if bad:
                raise ValueError(bad)
            try:
                raw = inputs.strategy_lines(strategy)
            except ValueError as error:
                if not strategy.strip():
                    raise ValueError("Paste your Ovid search lines in step 1 (the numbered "
                                     "lines from a published review's appendix), or open Load "
                                     "an example strategy.") from error
                raise
            if len(raw) > MAX_LINES:
                raise ValueError(f"a strategy can have at most {MAX_LINES} lines here")
            if any(len(line) > MAX_LINE_CHARS for line in raw):
                raise ValueError(f"a strategy line can have at most {MAX_LINE_CHARS:,} "
                                 "characters here")
            if path == "/translate":
                return shown(checked(raw))
            if path == "/export":
                if not translation(raw)[-1]["query"]:
                    return shown(checked(raw))
                return self._download(raw, form.get("format", [""])[0])
            studies = inputs.pmids(known, "Known studies")
            if len(studies) > MAX_PMIDS:
                raise ValueError(f"at most {MAX_PMIDS} known studies can be given here")
            if not translation(raw)[-1]["query"]:
                return shown(checked(raw))
            added = self._combined(who)
            if not self.state.busy.acquire(blocking=False):
                raise ValueError("another search is still running; try again when it has finished")
            try:
                return self._send(run_view(raw, studies, self.state.client(), terms,
                                           self.state.registry(), words,
                                           self.state.europepmc(), typed=strategy,
                                           line_counts=counts, who=added, who_value=who,
                                           note=note, portal=portal,
                                           isrctn_client=(self.state.isrctn()
                                                          if want_isrctn else None),
                                           ctis_client=(self.state.ctis()
                                                        if want_ctis else None),
                                           euctr_client=(self.state.euctr()
                                                         if want_euctr else None)))
            finally:
                self.state.busy.release()
        except (ValueError, eutils.PubMedError, OSError) as error:
            return shown(problem(str(error)))
        except Exception as error:  # a fault of ours: say so, and keep serving
            return shown(problem(f"Synthesis Search failed ({type(error).__name__}: {error})"), 500)


class Handler(BaseHTTPRequestHandler):
    server_version = "Synthesis Search"
    timeout = 30

    def log_message(self, *args):  # searches are not written to the console
        pass

    def _write(self, reply):
        # Presentation only: keep the underlying page outputs, downloadable records and
        # recorded JS/Python replay fixtures unchanged.
        content = reply.body
        if reply.kind != "file":
            content = content.replace("<main>", "<main><p class='mut' id='ams-brand'>"
                                      "Search support for the Ahmad Meta-analysis System (AMS): PSX for independently checked screening and extraction; Ahmad Meta for statistical analysis."
                                      "</p>", 1)
        body = content.encode("utf-8", "replace")
        self.send_response(reply.status)
        if reply.kind == "file":
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.send_header("Content-Disposition", f'attachment; filename="{reply.name}"')
        else:
            self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        if reply.kind != "file":
            self.send_header("X-Frame-Options", "DENY")
            self.send_header("Referrer-Policy", "same-origin")
        self.end_headers()
        self.wfile.write(body)

    def _body(self):
        """(fields, dropped files). Text forms stay small; an export may be large."""
        kind = self.headers.get("Content-Type", "")
        multipart = kind.lower().startswith("multipart/form-data")
        length = self.headers.get("Content-Length", "")
        if not length.isdecimal():
            raise OverflowError
        if int(length) > (MAX_UPLOAD if multipart else MAX_BODY):
            self._discard(int(length))
            raise OverflowError
        raw = self.rfile.read(int(length))
        if not multipart:
            return parse_qs(raw.decode("utf-8", "replace")), []
        fields, files = forms.parse(kind, raw)
        if sum(len(v) for values in fields.values() for v in values) > MAX_BODY:
            raise OverflowError  # the text of a form stays small; only the file may be large
        return fields, files.get("upload", [])

    def _discard(self, length, cap=200_000_000):
        """Read and drop an oversized body, so the browser can read the reply."""
        left = min(length, cap)
        while left > 0:
            chunk = self.rfile.read(min(left, 1 << 20))
            if not chunk:
                break
            left -= len(chunk)
        self.close_connection = True

    def _local(self):
        """Only this computer's own pages may use the server."""
        port = self.server.server_address[1]
        host = self.headers.get("Host", "")
        if host not in (f"127.0.0.1:{port}", f"localhost:{port}"):
            return False
        origin = self.headers.get("Origin")
        if origin is not None and origin != f"http://{host}":
            return False
        return self.headers.get("Sec-Fetch-Site") in (None, "same-origin", "none") \
            or self.command == "GET"

    def do_GET(self):
        if not self._local():
            return self._write(Reply(page(problem("this address is not allowed")), 403))
        url = urlsplit(self.path)
        self._write(Pages(self.server).get(url.path, parse_qs(url.query),
                                           self.headers.get("Sec-Fetch-Site")))

    def do_POST(self):
        if not self._local():
            return self._write(Reply(page(problem("this request did not come from this page")),
                                     403))
        big = int(self.headers.get("Content-Length", "0") or 0) > MAX_BODY \
            if self.headers.get("Content-Length", "").isdecimal() else False
        self._write(Pages(self.server).post(self.path, self._body, big))



class State:
    """What the pages share: how to make a search client (a new one, with its own request
    budget, per search), the WHO files read so far (memory only) and the locks. No sockets, so
    a page that runs in a browser can use it too."""

    def __init__(self, client=eutils.PubMed, registry_client=registry.Registry,
                 europepmc_client=europepmc.EuropePMC, downloads=None,
                 isrctn_client=isrctn.Isrctn, ctis_client=ctis.Ctis,
                 euctr_client=euctr.Euctr):
        self.client = client
        self.registry = registry_client
        self.europepmc = europepmc_client
        self.isrctn = isrctn_client
        self.ctis = ctis_client
        self.euctr = euctr_client
        self.uploads = OrderedDict()  # fingerprint: (file name, parsed export), memory only
        self.lock = threading.Lock()  # guards uploads
        self.gate = threading.Semaphore(1)  # one large file is read at a time
        # Where a browser saves WHO's export.
        self.downloads = Path(downloads) if downloads else Path.home() / "Downloads"
        self.busy = threading.Lock()

    def hold(self, sha, name, parsed):
        """Keep what was read from a dropped file (not the file) for later steps of the same
        search; the oldest are let go."""
        name = "".join(c for c in name.replace("\\", "/").split("/")[-1] if c.isprintable())[:80]
        with self.lock:
            self.uploads.pop(sha, None)
            self.uploads[sha] = (name or "export.xml", parsed)
            while len(self.uploads) > KEPT_UPLOADS:
                self.uploads.popitem(last=False)


class Server(State, ThreadingHTTPServer):
    # On Windows address reuse would let a second server share the port unnoticed.
    allow_reuse_address = False
    daemon_threads = True

    def __init__(self, port=8000, **options):
        ThreadingHTTPServer.__init__(self, ("127.0.0.1", port), Handler)
        State.__init__(self, **options)


def serve(port=8000):
    with Server(port) as server:
        print(f"Synthesis Search is at http://127.0.0.1:{server.server_address[1]}/  (Ctrl+C stops it)",
              flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
    return 0
