"""Build app/synthesis-search.html: one file, no Python, no runtime, nothing to download.

The JavaScript port in js/ (checked against the Python by js/test_golden.mjs and
js/test_golden2.mjs) is bundled into the page together with a small shell: the form, the
routes and the download. It translates an Ovid MEDLINE strategy to PubMed, runs it on PubMed from
the browser (NCBI allows that), reports which known studies it misses, and saves the records. With
words in the "What to look for" boxes it also searches ClinicalTrials.gov (its API allows browser
requests) and groups the trials by their linked PubMed papers.
Not in this version: the other trial registers (ISRCTN, CTIS, the EU register), Europe PMC, WHO files,
the self-test page.

    python scripts/build_html.py        writes app/synthesis-search.html and dist/bundle.js
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
JS = ROOT / "js"
OUT = ROOT / "app" / "synthesis-search.html"   # tracked: the file people download
BUNDLE_OUT = ROOT / "dist" / "bundle.js"
EXAMPLES = ROOT / "data" / "benchmark" / "clef2019-intervention-dev.json"

IMPORT_NAMED = re.compile(r"""import\s*\{([^}]*)\}\s*from\s*["']\./(\w+)\.js["'];?""")
IMPORT_STAR = re.compile(r"""import\s*\*\s*as\s+(\w+)\s+from\s*["']\./(\w+)\.js["'];?""")
EXPORT_DECL = re.compile(r"^export\s+(async\s+function\*?|function\*?|class|const|let|var)\s+(\w+)", re.M)
EXPORT_LIST = re.compile(r"^export\s*\{([^}]*)\};?", re.M)


def modules():
    """{name: source} for every module that ships (not the tests)."""
    return {p.stem: p.read_text(encoding="utf-8") for p in sorted(JS.glob("*.js"))}


def dependencies(source):
    return [m.group(2) for m in IMPORT_NAMED.finditer(source)] + \
           [m.group(2) for m in IMPORT_STAR.finditer(source)]


def order(sources):
    """Dependencies first. A cycle is an error: the bundle could not start."""
    done, seen, result = set(), set(), []

    def visit(name, path):
        if name in done:
            return
        if name in seen:
            raise SystemExit("import cycle: " + " -> ".join(path + [name]))
        seen.add(name)
        for dep in dependencies(sources[name]):
            if dep not in sources:
                raise SystemExit(f"{name} imports ./{dep}.js, which is not in js/")
            visit(dep, path + [name])
        done.add(name)
        result.append(name)

    for name in sources:
        visit(name, [])
    return result


def convert(name, source):
    """One ES module as a function that returns its exports."""
    if re.search(r"^export\s+(default|\*)", source, re.M):
        raise SystemExit(f"{name}: export default / export * are not supported by this bundler")
    names = []

    def named(match):
        parts = []
        for item in match.group(1).split(","):
            item = item.strip()
            if not item:
                continue
            if " as " in item:
                original, alias = (s.strip() for s in item.split(" as "))
                parts.append(f"{original}: {alias}")
            else:
                parts.append(item)
        return f"const {{{', '.join(parts)}}} = __m.{match.group(2)};"

    source = IMPORT_NAMED.sub(named, source)
    source = IMPORT_STAR.sub(lambda m: f"const {m.group(1)} = __m.{m.group(2)};", source)

    def declared(match):
        names.append((match.group(2), match.group(2)))
        return f"{match.group(1)} {match.group(2)}"

    source = EXPORT_DECL.sub(declared, source)

    def listed(match):
        for item in match.group(1).split(","):
            item = item.strip()
            if not item:
                continue
            if " as " in item:
                original, alias = (s.strip() for s in item.split(" as "))
                names.append((alias, original))
            else:
                names.append((item, item))
        return ""

    source = EXPORT_LIST.sub(listed, source)
    if re.search(r"^\s*(import|export)\s", source, re.M):
        raise SystemExit(f"{name}: an import or export form this bundler does not handle")
    members = ", ".join(a if a == b else f"{a}: {b}" for a, b in dict.fromkeys(names))
    return f"__m.{name} = (() => {{\n{source}\nreturn {{ {members} }};\n}})();\n"


def bundle():
    sources = modules()
    parts = ["const __m = {};\n"] + [convert(n, sources[n]) for n in order(sources)]
    return "".join(parts)


SHELL = r'''
const EXAMPLES = __EXAMPLES__;
const A = __m.app_api, G = __m.generated;
const esc = (t) => String(t).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
  .replace(/"/g, "&quot;").replace(/'/g, "&#x27;");

const HEADER = "<header class='top'><div class='wrap'><a class='brand' href='/'><span class='logo' " +
  "aria-hidden='true'>S</span>Synthesis Search</a><nav><a href='/'>Search</a>" +
  "<button type='button' class='theme' id='theme' aria-label='Switch between light and dark colours'>Theme</button></nav></div></header>";
const THEME_CSS = ".runbar{position:sticky;bottom:0;z-index:5;display:flex;gap:8px;flex-wrap:wrap;padding:10px 0;background:var(--bg);border-top:1px solid var(--line)}.runbar button{margin:0}" +
  ".top .theme{margin:0 0 0 6px;padding:5px 12px;background:transparent;color:var(--mut);" +
  "border:1px solid var(--line);font-weight:500;font-size:.88rem}.top .theme:hover{background:var(--soft);opacity:1}";
const LINES_CSS = ".lines{margin:14px 0 0}.lines h3{font-size:.95rem;margin:0 0 8px}" +
  ".lrow{display:grid;grid-template-columns:auto 2.2rem 1fr auto;gap:4px 10px;align-items:start;padding:8px 0;" +
  "border-top:1px solid var(--line)}.lrow:first-of-type{border-top:0}.lrow input[type=checkbox]{margin:0;width:24px;height:24px}" +
  ".lnum{font:600 .8rem ui-monospace,Consolas,monospace;background:var(--soft);color:var(--accent);border-radius:5px;" +
  "padding:2px 0;text-align:center}.ltext{font:13.5px/1.5 ui-monospace,'SF Mono',Consolas,monospace;overflow-wrap:anywhere}" +
  ".lpub{grid-column:3;font:12.5px/1.5 ui-monospace,Consolas,monospace;color:var(--mut);overflow-wrap:anywhere}" +
  ".lstat{grid-column:3;font-size:.82rem}.lstat .ok{color:var(--good)}.lstat .diff{color:var(--warn)}.lstat .no{color:var(--bad)}" +
  ".k-op{font-weight:700;color:var(--accent)}.k-tag{color:var(--good);text-decoration:underline dotted;text-underline-offset:3px}" +
  ".k-heading{color:var(--warn);font-weight:600}.k-ref{background:var(--soft);border-radius:3px;padding:0 3px}.k-quote,.k-paren{color:var(--mut)}" +
  ".lcount{margin-left:10px;color:var(--mut);font-variant-numeric:tabular-nums}.lcount.diff{color:var(--warn)}" +
  ".lbar{display:flex;gap:8px;flex-wrap:wrap;align-items:center;margin:10px 0 0}" +
  ".lbar button,.lrow button{margin:0;padding:5px 12px;font-size:.85rem;background:transparent;color:var(--accent);" +
  "border:1px solid var(--accent)}.lrow button:disabled{opacity:.4;cursor:not-allowed;color:var(--mut);border-color:var(--line)}" +
  ".lbar input[type=text]{flex:1;min-width:12ch;width:auto}.lbar input.yr{flex:none;width:6.5ch;padding:6px 8px}.lmsg{min-height:1.4em;font-size:.88rem;margin:6px 0 0}" +
  ".lprev{grid-column:3;font-size:.85rem;margin:2px 0 0}.lprev ol{margin:4px 0 4px 1.2em;padding:0}.lprev li{margin:2px 0}" +
  ".tools{margin:14px 0 0;border-top:1px solid var(--line);padding-top:10px}.tools summary{cursor:pointer;font-weight:600}" +
  ".mhit{padding:8px 0;border-top:1px solid var(--line)}.mhit:first-child{border-top:0}.mgrid{width:100%;border-collapse:collapse;font-size:.88rem;margin:8px 0}" +
  ".mgrid th,.mgrid td{text-align:left;padding:5px 8px;border-top:1px solid var(--line)}.mgrid button{margin:0;padding:3px 10px;font-size:.8rem}" +
  ".rmwrap{display:flex;flex-direction:column;align-items:flex-start;gap:2px}@media (max-width:560px){.lrow{grid-template-columns:auto 2.2rem 1fr}.lrow>.rmwrap{grid-column:3}}";
const THEME_KEY = "allsearch-theme";
function setTheme(t) {
  if (t) document.documentElement.setAttribute("data-theme", t);
  try { if (t) localStorage.setItem(THEME_KEY, t); } catch (e) { /* storage may be blocked: the choice then lasts for this visit */ }
}
function currentTheme() {
  const t = document.documentElement.getAttribute("data-theme");
  if (t) return t;
  return window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
}
try { setTheme(localStorage.getItem(THEME_KEY)); } catch (e) { /* no stored choice */ }
const KEY_STORE = "allsearch-ncbi-key";
let apiKey = "";          // an NCBI API key, if the user gave one: kept in this tab, saved only if they ask
const getKey = () => apiKey;
const pause = () => (apiKey ? A.DELAY_WITH_KEY : A.DELAY_NO_KEY);
try { const k = localStorage.getItem(KEY_STORE); if (k && A.validKey(k)) apiKey = k; } catch (e) { /* no stored key */ }
function keyPanel() {
  const state = apiKey ? "An NCBI API key is in use: searches may go three times faster (10 requests a second)."
    : "No key: searches are paced at 3 requests a second, which is NCBI's limit without one.";
  return "<details class='card keybox'><summary>NCBI API key (optional)</summary>" +
    `<p class='mut' id='keystate'>${state}</p>` +
    "<p class='mut'>A free key from your NCBI account (Settings, API Key Management) raises PubMed's limit. " +
    "It is sent only to NCBI, in the body of each request, never in a web address, and is not put in any report or export. " +
    "NCBI's rule still applies: jobs of more than 100 requests only at weekends or 9 PM to 5 AM US Eastern.</p>" +
    "<label for='apikey'>API key</label><input id='apikey' type='password' autocomplete='off' spellcheck='false' maxlength='64'>" +
    "<label class='inline'><input type='checkbox' id='keysave'> Remember it in this browser</label>" +
    "<div class='lbar'><button type='button' data-key='save'>Use this key</button>" +
    "<button type='button' data-key='clear'>Remove key</button></div><p class='lmsg' id='keymsg' role='status'></p></details>";
}
const FOOT_TEXT = "<p class='foot'>Synthesis Search runs in this page. Your strategy and known PubMed IDs are stored only if you tick Keep, and an API key only if you tick Remember; the light or dark choice is also remembered. Text or PubMed IDs are sent to PubMed (NCBI) when you run a search, count lines, preview records, find a MeSH heading, read your known studies or chase citations, and to ClinicalTrials.gov if you type words for it, and nowhere else. Early " +
  "test version: it does not replace a trained searcher.</p>";
const foot = () => keyPanel() + FOOT_TEXT;
const TOOLS = "<details class='tools' id='tools'><summary>Find MeSH headings &middot; MeSH of your known studies</summary>" +
  "<div class='lbar'><label for='meshq' class='mut' style='margin:0;font-weight:500'>Find a MeSH heading</label>" +
  "<input type='text' id='meshq' maxlength='80' placeholder='e.g. heart failure' autocomplete='off'><button type='button' data-tool='mesh'>Find</button></div>" +
  "<div id='meshres' class='mut' role='status'></div>" +
  "<div class='lbar'><button type='button' data-tool='grid'>MeSH headings of my known studies</button>" +
  "<span class='mut'>Reads the studies in step 2 from PubMed (one request) and shows which headings they share and whether your strategy uses them.</span></div>" +
  "<div id='gridres' role='status'></div>" +
  "<div class='lbar'><button type='button' data-tool='chase'>Records citing or cited by my known studies</button>" +
  "<span class='mut'>Citation chasing in PubMed's own links: which linked records your search does not retrieve (about 6 requests).</span></div>" +
  "<div id='chaseres' role='status'></div></details>";
document.addEventListener("click", (e) => {
  const b = e.target.closest && e.target.closest("[data-key]");
  if (!b) return;
  const msg = document.getElementById("keymsg"), box = document.getElementById("apikey");
  if (b.dataset.key === "clear") {
    apiKey = ""; try { localStorage.removeItem(KEY_STORE); } catch (err) { /* nothing stored */ }
    if (box) box.value = "";
  } else {
    const k = (box && box.value || "").trim();
    if (!A.validKey(k)) { if (msg) msg.textContent = "That does not look like an NCBI API key (letters and digits only, 20 to 64 of them)."; return; }
    apiKey = k; if (box) box.value = "";
    const save = document.getElementById("keysave");
    try { if (save && save.checked) localStorage.setItem(KEY_STORE, k); else localStorage.removeItem(KEY_STORE); }
    catch (err) { /* storage blocked: the key lasts for this visit */ }
  }
  const st = document.getElementById("keystate");
  if (st) st.textContent = apiKey ? "An NCBI API key is in use: searches may go three times faster (10 requests a second)." : "No key: searches are paced at 3 requests a second, which is NCBI's limit without one.";
  if (msg) msg.textContent = apiKey ? "Key set." : "Key removed.";
});
const BUSY = "<div class='busy' id='busy' role='alertdialog' aria-label='Searching' tabindex='-1'><div " +
  "class='spin'></div><p><b>Searching&hellip;</b></p><p class='mut'>PubMed and the registry are asked politely, one request " +
  "at a time, so this takes about half a minute. Keep this tab open.</p><p><button type='button' id='cancelrun'>Cancel (your strategy stays)</button></p></div>";

function chooser() {
  const links = EXAMPLES.map((e) => `<li><a href='/?example=${esc(e.id)}'>${esc(e.title)}</a></li>`).join("");
  return links ? `<details class='card'><summary>Load an example strategy (${EXAMPLES.length})</summary>` +
    `<ul>${links}</ul></details>` : "";
}

const MAX_FIELD = 500;
const TERM_NAMES = ["other", "condition", "intervention"];

// The trial-register boxes, as web.page writes them (the ticks for the other registers are not here).
function trialsFieldset(terms) {
  const v = (n) => esc((terms || {})[n] || "");
  return "<fieldset><legend><span class='num'>3</span>Trial registers <span class='opt'>optional</span></legend>" +
    "<p class='mut'>Type what you are looking for, as in PubMed: words (all must appear), &quot;exact phrases&quot;, " +
    "and OR between alternatives. Leave it empty to search PubMed only.</p>" +
    "<label for='other'>What to look for</label>" +
    `<input id='other' name='other' maxlength='${MAX_FIELD}' placeholder='sacubitril &quot;heart failure&quot; OR entresto' ` +
    `value='${v("other")}'>` +
    "<details><summary>Narrow by condition or treatment (optional)</summary>" +
    "<label for='condition'>Condition or disease (words kept together as a phrase)</label>" +
    `<input id='condition' name='condition' maxlength='${MAX_FIELD}' value='${v("condition")}'>` +
    "<label for='intervention'>Intervention or treatment (words kept together as a phrase)</label>" +
    `<input id='intervention' name='intervention' maxlength='${MAX_FIELD}' value='${v("intervention")}'></details>` +
    "<p class='mut'>ClinicalTrials.gov is searched when you type words. The other registers are not in this " +
    "version.</p></fieldset>";
}

function form(strategy, known, counts, terms) {
  return "<form method='post' action='/translate'>" +
    "<fieldset><legend><span class='num'>1</span>Your Ovid MEDLINE strategy</legend>" +
    "<p class='mut'>Paste the numbered search lines from the appendix of a published review (an " +
    "<b>Ovid MEDLINE</b> strategy). A plain-English question will not work. No strategy yet? Open " +
    "<b>Load an example strategy</b> above.</p>" +
    "<label for='s'>Search strategy, one line per row</label>" +
    "<textarea id='s' name='strategy' rows='12' spellcheck='false' placeholder='exp Asthma/\nasthma*.ti,ab.\n1 or 2'>\n" +
    esc(strategy) + "</textarea><div class='lines' id='lines'></div>" + TOOLS + "</fieldset>" +
    "<fieldset><legend><span class='num'>2</span>Studies you know are relevant <span class='opt'>optional</span></legend>" +
    "<label for='k'>PubMed IDs (PMID: the number on a paper's PubMed page), one per row. They show which " +
    "known papers your search misses.</label><textarea id='k' name='known' rows='4'>\n" + esc(known) +
    "</textarea></fieldset>" + trialsFieldset(terms) +
    "<div class='actions'><label class='check'><input type='checkbox' name='counts' value='1'" +
    (counts ? " checked" : "") + ">Count the records for every line, to compare with Ovid (one more request " +
    "per line; slower)</label><label class='check'><input type='checkbox' id='keepdraft'>Keep my strategy and PubMed IDs in this browser (saved only if you tick this)</label>" +
    "<p class='mut'>Checking happens in this page. Running sends the strategy and the PubMed IDs to NCBI " +
    "(PubMed), and the words for the trial registers to ClinicalTrials.gov. Nothing is stored unless you tick Keep. It takes about " +
    "half a minute.</p></div>" +
    "<div class='runbar'><button formaction='/run'>Run the search (sends to NCBI)</button>" +
    "<button class='second' formaction='/translate#translation'>Check the translation (this page only)</button></div></form>";
}

function shell(body, { strategy = "", known = "", counts = false, terms = {}, heading = "" } = {}) {
  const hero = !body ?
    "<section class='hero'><h1>Check an Ovid strategy and run it on PubMed</h1><p class='lede'>Paste an Ovid " +
    "MEDLINE strategy to see how each line translates, and run it on PubMed. Free, with no Embase and no paid " +
    "sources. This version searches PubMed and, if you give it words, ClinicalTrials.gov.</p><div class='chips'>" +
    "<span class='chip'>PubMed</span><span class='chip'>ClinicalTrials.gov</span></div><p class='mut'>Early test version: not yet reliable for every " +
    "strategy.</p></section>" + G.GUIDE_OPEN.replace("<details class='card' open>", "<details class='card'>") + chooser() :
    `<h1 class='pagehead'>${esc(heading || "Translation and checks")}</h1>` + chooser();
  const fixed = body.replace(/<th>/g, "<th scope='col'>");
  return "<!doctype html><html lang='en'><head><meta charset='utf-8'><meta name='viewport' " +
    "content='width=device-width,initial-scale=1'><title>Synthesis Search</title><style>" + G.CSS + THEME_CSS + LINES_CSS + "</style></head><body>" +
    HEADER + "<main>" + hero + form(strategy, known, counts, terms) + fixed + foot() + "</main>" + BUSY + "</body></html>";
}

let started = false;
// A live region that survives page redraws, and focus helpers, so a screen-reader user hears that something happened.
let liveNode = null, liveTimer = null;
function announce(message) {
  if (!message) return;
  clearTimeout(liveTimer);
  if (!liveNode) {
    liveNode = document.createElement("div");
    liveNode.id = "announce"; liveNode.setAttribute("role", "status"); liveNode.setAttribute("aria-live", "polite");
    liveNode.style.cssText = "position:absolute;left:-9999px;width:1px;height:1px;overflow:hidden";
  }
  if (!document.body.contains(liveNode)) document.body.appendChild(liveNode);
  liveNode.textContent = "";
  liveTimer = setTimeout(() => {
    if (!document.body.contains(liveNode)) document.body.appendChild(liveNode);   // the page may have been redrawn meanwhile
    liveNode.textContent = message;
  }, 60);
}
function focusHeading() {
  const h = document.querySelector("h1");
  if (h) { h.setAttribute("tabindex", "-1"); h.focus({ preventScroll: true }); }
  window.scrollTo(0, 0);   // a new report: show its summary, not the place the old form was scrolled to
}
// Take a keyboard or screen-reader user to what changed. False if it is not on the page.
function focusOn(selector) {
  const el = document.querySelector(selector);
  if (!el) return false;
  if (!el.matches("button,input,textarea,select,a[href]")) el.setAttribute("tabindex", "-1");
  el.focus({ preventScroll: true });
  if (el.matches(".card.bad")) el.scrollIntoView({ block: "center" });   // the reason must be on screen
  return true;
}
// A search that could not be run: put the reason on screen. A refused strategy comes back as its
// translation, which opens with why; anything else is a red card. False if it is neither.
function showReason() {
  if (focusOn("#translation")) { document.getElementById("translation").scrollIntoView({ block: "start" }); return true; }
  return focusOn("main .card.bad");
}
function render(html) {
  // A results report is a whole document; the other answers are the body for the shell.
  const cleaned = html.replace("<a href='/who'>WHO trial registers</a><a href='/scoreboard'>Self-test</a>", "");
  const doc = new DOMParser().parseFromString(cleaned, "text/html");
  const style = doc.head.querySelector("style");
  let tag = document.getElementById("page-style");
  if (!tag) { tag = document.createElement("style"); tag.id = "page-style"; document.head.appendChild(tag); }
  if (style) tag.textContent = style.textContent + THEME_CSS;
  document.title = doc.title || "Synthesis Search";
  document.body.innerHTML = doc.body.innerHTML;
  // Presentation only; no change to the replayed report HTML or downloadable records.
  const main = document.querySelector("main");
  if (main) main.insertAdjacentHTML("afterbegin", "<p class='mut' id='ams-brand'>Search support for the Ahmad Meta-analysis System (AMS): PSX for independently checked screening and extraction; Ahmad Meta for statistical analysis.</p>");
  // A results report has its own header: give it the same light/dark button as the form page.
  const nav = document.querySelector("header.top nav");
  if (nav && !document.getElementById("theme")) {
    nav.insertAdjacentHTML("beforeend", "<button type='button' class='theme' id='theme' aria-label='Switch between light and dark colours'>Theme</button>");
  }
  started = true;
}

function showShell(body, state) { render(shell(body, state)); showLines(restoreDraft()); }

// ---- The line-by-line view of the strategy box. The box stays the only truth: every button here
// rewrites its text, and the lines are read again by the same parser and translator as a paste.
const B = __m.builder, T = __m.translation, IN = __m.inputs, FL = __m.filters;
const PV = __m.preview, MF = __m.meshfind, KM = __m.knownmesh, DR = __m.draft, CH = __m.chase;
function readLines() {
  const box = document.getElementById("s");
  if (!box || !box.value.trim()) return { lines: [] };
  if (tooLong(box.value)) return { lines: [], error: tooLong(box.value) };
  try { return { lines: IN.strategyLines(box.value) }; } catch (e) { return { lines: [], error: e.message }; }
}
const counted = new Map();       // PubMed query -> records, kept while the page is open
let counting = false;
const MAX_COUNT = 40;
const paint = (text, joins) => B.highlight(text, joins).map((t) => t.kind === "plain" ? esc(t.text) :
  `<span class='k-${t.kind}'>${esc(t.text)}</span>`).join("");
const past = [], future = [];     // earlier and later box texts, for the buttons' undo and redo
function showLines(message) {
  const host = document.getElementById("lines");
  if (!host) return;
  keepDraft();
  const had = document.activeElement && host.contains(document.activeElement) ? document.activeElement : null;
  const hadAttrs = had ? ["data-act", "data-line", "data-id"].filter((a) => had.hasAttribute(a)).map((a) => [a, had.getAttribute(a)]) : [];
  const kept = new Set([...host.querySelectorAll("input[data-line]:checked")].map((c) => c.dataset.line));
  const { lines, error } = readLines();
  let rows = [], can = [], problem = error || "";
  if (lines.length) {
    try { rows = T.translation(lines); can = B.removable(lines); } catch (e) { problem = e.message; }
  }
  let lastNote = "";
  const items = rows.map((r) => {
    const firstNote = r.notes.length ? String(r.notes[0].text || "").slice(0, 200) : "";
    const sameNote = firstNote && firstNote === lastNote;
    if (firstNote) lastNote = firstNote;
    const status = r.refused ? `<span class='no'>Not searched: ${esc(r.refused)}${/does not join/.test(r.refused) ? " Tick this line and another, then press AND or OR to combine them." : ""}</span>` :
      r.notes.length ? `<span class='diff'>Translated, ${r.notes.length} difference${r.notes.length > 1 ? "s" : ""} from Ovid. ${sameNote ? "Same first difference as the line above." : esc(firstNote)}${r.notes.length > 1 ? " (all under Check the translation)" : ""}</span>` :
      "<span class='ok'>Translated</span>";
    const n = counted.get(r.query);
    const cnt = n === undefined ? "" : ` <span class='lcount${n === 0 ? " diff" : ""}'>${n.toLocaleString("en-GB")} records in PubMed</span>`;
    const q = r.query ? `<div class='lpub'>${esc(r.query.length > 160 ? r.query.slice(0, 160) + " …" : r.query)}</div>` : "";
    const pv = r.query ? previews.get(r.query) : undefined;
    const pbtn = r.query ? ` <button type='button' data-act='preview' data-line='${r.number}' aria-expanded='${pv ? "true" : "false"}' aria-label='${pv ? "Hide" : "Preview"} records for line ${r.number}'>${pv ? "Hide records" : "Preview records"}</button>` : "";
    const prev = !pv ? "" : "<div class='lprev'>" + (pv.items.length ? "<ol>" + pv.items.map((i) => {
      const href = PV.pubmedLink(i.pmid);
      return `<li>${href ? `<a href='${href}' target='_blank' rel='noopener noreferrer'>${esc(i.title || "(no title)")}</a>` : esc(i.title || "(no title)")} <span class='mut'>${esc(i.year)}</span></li>`;
    }).join("") + "</ol>" : "<div class='mut'>PubMed found no records for this line.</div>") +
      `<span class='mut'>The first ${pv.items.length} of ${pv.count.toLocaleString("en-GB")}, in PubMed's own order.</span></div>`;
    return `<div class='lrow'><input type='checkbox' data-line='${r.number}'${kept.has(String(r.number)) ? " checked" : ""} aria-label='Select line ${r.number}'>` +
      `<span class='lnum'>${r.number}</span><div class='ltext'>${paint(r.text, r.combines)}</div>` +
      `<div class='rmwrap'><button type='button' data-act='remove' data-line='${r.number}'${can.includes(r.number) ? "" : " disabled"} ` +
      `title='${can.includes(r.number) ? "Remove this line" : "A later line uses this line"}' aria-label='${can.includes(r.number) ? "Remove line " + r.number : "Line " + r.number + " cannot be removed: a later line uses it"}'>Remove</button>${can.includes(r.number) ? "" : "<span class='mut' style='font-size:.78rem'>used by a later line</span>"}</div>${q}<div class='lstat'>${status}${cnt}${pbtn}</div>${prev}</div>`;
  }).join("");
  host.innerHTML = (rows.length ? "<h3>Your lines, as PubMed will read them</h3>" + items : "") +
    "<div class='lbar'><label for='newline' class='mut' style='margin:0;font-weight:500'>Add a line</label>" +
    "<input type='text' id='newline' maxlength='2000' placeholder='e.g. asthma*.ti,ab.' autocomplete='off'>" +
    "<button type='button' data-act='add'>Add</button></div>" +
    (rows.length > 1 ? "<div class='lbar'><span class='mut'>Tick two or more lines, then join them:</span>" +
      "<button type='button' data-act='and'>AND</button><button type='button' data-act='or'>OR</button>" +
      "<button type='button' data-act='not'>NOT</button></div>" : "") +
    (rows.length ? "<div class='lbar'><span class='mut'>Add:</span>" +
      FL.FILTERS.map((f) => `<button type='button' data-act='filter' data-id='${esc(f.id)}' title='${esc(f.source)}'>${esc(f.name)}</button>`).join("") +
      "<button type='button' data-act='humans'>Humans</button><button type='button' data-act='english'>English</button>" +
      "<label for='y1' class='mut' style='margin:0;font-weight:500'>Years</label>" +
      "<input type='text' id='y1' class='yr' inputmode='numeric' maxlength='4' size='4' style='width:5.5ch' placeholder='2016'>" +
      "<input type='text' id='y2' class='yr' inputmode='numeric' maxlength='4' size='4' style='width:5.5ch' aria-label='Last year' placeholder='2024'>" +
      "<button type='button' data-act='years'>Add years</button></div>" : "") +
    (past.length || future.length ? "<div class='lbar'><button type='button' data-act='undo'" + (past.length ? "" : " disabled") +
      ">Undo</button><button type='button' data-act='redo'" + (future.length ? "" : " disabled") + ">Redo</button>" +
      "<span class='mut'>Undoes changes made with these buttons.</span></div>" : "") +
    (rows.length ? "<div class='lbar'><button type='button' data-act='count'" + (counting ? " disabled" : "") + ">" +
      (counting ? "Counting…" : "Count records for each line") + "</button><span class='mut'>One PubMed request per line, " +
      "at most " + MAX_COUNT + " lines.</span></div>" : "") +
    `<p class='lmsg ${problem ? "bad" : "mut"}' id='lmsg' role='status'>${esc(problem || message)}</p>` +
    "<p class='mut' style='font-size:.82rem;margin:4px 0 0'>Keys: Enter adds the line you typed &middot; Ctrl+Enter runs the search &middot; " +
    "Ctrl+Z undoes a change made with these buttons.</p>";
  if (had) {
    // The clicked control was replaced: put focus on its new copy, or on the list when it is gone.
    const again = hadAttrs.length ? [...host.querySelectorAll("button:not(:disabled), input")].find((el) => hadAttrs.every(([a, v]) => el.getAttribute(a) === v)) : null;
    if (again) again.focus({ preventScroll: true }); else { host.setAttribute("tabindex", "-1"); host.focus({ preventScroll: true }); }
  }
  if (message) announce(message);
}
function setLines(lines) {
  const box = document.getElementById("s");
  past.push(box.value); future.length = 0;
  box.value = "\n" + lines.join("\n");
  showLines("");
}
let lineTimer = null;
document.addEventListener("input", (e) => {
  if (e.target && e.target.id === "s") { clearTimeout(lineTimer); lineTimer = setTimeout(() => showLines(""), 250); }
  if (e.target && (e.target.id === "s" || e.target.id === "k")) keepDraft();
});
function stepHistory(from, to) {
  const box = document.getElementById("s");
  if (!from.length) return;
  to.push(box.value); box.value = from.pop(); showLines("");
}
document.addEventListener("keydown", (e) => {
  const t = e.target, field = t && (t.tagName === "INPUT" || t.tagName === "TEXTAREA");
  const mod = e.ctrlKey || e.metaKey;
  if (e.key === "Enter" && t && t.id === "meshq") { e.preventDefault(); findMesh(); return; }
  if (e.key === "Enter" && t && t.id === "newline") { e.preventDefault(); document.querySelector("[data-act=add]").click(); return; }
  if (e.key === "Enter" && t && (t.id === "y1" || t.id === "y2")) { e.preventDefault(); document.querySelector("[data-act=years]").click(); return; }
  if (e.key === "Enter" && mod && t && t.id === "s") {
    e.preventDefault();
    const form = t.form, run = form && form.querySelector("button[formaction='/run']");
    if (form && run) form.requestSubmit(run);
    return;
  }
  if (mod && !field && (e.key === "z" || e.key === "Z") && !e.shiftKey) { e.preventDefault(); stepHistory(past, future); }
  else if (mod && !field && (e.key === "y" || ((e.key === "z" || e.key === "Z") && e.shiftKey))) { e.preventDefault(); stepHistory(future, past); }
});
// ---- Look at the first records of a line (Ovid "display", PubMed's result list).
const previews = new Map();      // PubMed query -> {count, items}, kept while the page is open
let previewing = false;
async function previewLine(n, lines) {
  if (previewing) return;
  let row;
  try { row = T.translation(lines)[n - 1]; } catch (e) { return; }
  if (!row || !row.query) return showLines("That line is not searched, so there is nothing to preview.");
  if (previews.has(row.query)) { previews.delete(row.query); return showLines(""); }
  previewing = true; showLines("Fetching the first records…");
  try { previews.set(row.query, await PV.previewRecords(client(), row.query)); showLines(""); }
  catch (err) { showLines("Preview stopped: " + failText(err)); }
  previewing = false;
}

// ---- Find MeSH headings (Ovid "map term to subject heading", MeSH on Demand).
let meshHits = [], gridRows = [];
// Only messages the page itself wrote are shown as they are; anything else (an odd reply from NCBI) gets a plain line.
const failText = (e) => (e && (e.name === "PubMedError" || e.name === "StrategyError") ? e.message :
  "PubMed sent a reply this page could not read. Try again in a minute.");
let meshSeq = 0;
async function findMesh() {
  const box = document.getElementById("meshq"), out = document.getElementById("meshres");
  if (!box || !out) return;
  const mine = ++meshSeq;
  out.textContent = "Looking…";
  try {
    const found = await MF.findHeadings(client(), box.value);
    if (mine !== meshSeq) return;
    meshHits = found;
    announce(found.length ? found.length + " MeSH heading" + (found.length > 1 ? "s" : "") + " found." : "No MeSH heading found.");
    out.innerHTML = meshHits.length ? meshHits.map((h, i) => {
      const scope = h.scope.length > 300 ? h.scope.slice(0, 300) + " …" : h.scope;
      const words = MF.wordsLine(h.heading, h.entry);
      return `<div class='mhit'><b>${esc(h.heading)}</b> <span class='mut'>MeSH ${esc(h.ui)}${h.year ? ", since " + esc(h.year) : ""}</span>` +
        (scope ? `<div class='mut'>${esc(scope)}</div>` : "") +
        `<div class='lbar'><button type='button' data-mesh='heading' data-i='${i}'>Add exp ${esc(h.heading)}/</button>` +
        (words ? `<button type='button' data-mesh='words' data-i='${i}' title='${esc(words)}'>Add its names as words</button>` : "") + "</div></div>";
    }).join("") : "No MeSH heading found. Try another word.";
  } catch (err) { if (mine === meshSeq) out.textContent = "Could not look up MeSH: " + failText(err); }
}
// ---- Citation chasing for the known studies (Citationchaser, "cited by").
let chasing = false;
async function chaseKnown() {
  const out = document.getElementById("chaseres"), k = document.getElementById("k");
  if (!out || !k || chasing) return;
  let ids, query = null, lastNo = 0;
  try { ids = IN.pmids(normKnown(k.value), "the known studies"); } catch (e) { out.textContent = e.message; return; }
  try { const rows = T.translation(readLines().lines); query = rows.length && !rows[rows.length - 1].refused ? rows[rows.length - 1].query : null; lastNo = rows.length ? rows[rows.length - 1].number : 0; } catch (e) { query = null; }
  chasing = true; out.textContent = "Following the links…";
  try {
    const r = await CH.chase(client(), ids, query);
    const list = r.outside.length ? "<ol>" + r.outside.map((i) => {
      const href = PV.pubmedLink(i.pmid);
      return `<li>${href ? `<a href='${href}' target='_blank' rel='noopener noreferrer'>${esc(i.title || "(no title)")}</a>` : esc(i.title || "(no title)")} <span class='mut'>${esc(i.year)}</span></li>`;
    }).join("") + "</ol>" : "";
    out.innerHTML = `<p>${r.citing.toLocaleString("en-GB")} records cite your known studies and ${r.cited.toLocaleString("en-GB")} are cited by them ` +
      `(${r.linked.toLocaleString("en-GB")} different records${r.capped ? "; only " + r.checked + " were checked, citing records first, so cited references may be left out" : ""}). ` +
      `Compared with your last line (line ${lastNo}; if that is a filter such as humans or years, records it removes count as outside). Your search retrieves ${r.retrieved.toLocaleString("en-GB")} of the ${r.checked.toLocaleString("en-GB")} checked; <b>${r.outsideCount.toLocaleString("en-GB")} lie outside it</b>.</p>` +
      (list ? `<p class='mut'>The first ${r.outside.length}, as leads to read (most will not be eligible):</p>${list}` : "") +
      "<p class='mut'>These are PubMed's own citation links: thin for older papers and for references that are not in PubMed. A record outside your search is a lead, not a proven miss.</p>";
  } catch (err) { out.textContent = "Could not follow the links: " + failText(err); }
  chasing = false;
}
// ---- The MeSH headings the known studies carry (Yale MeSH Analyzer).
let gridSeq = 0;
async function knownGrid() {
  const out = document.getElementById("gridres"), k = document.getElementById("k");
  if (!out || !k) return;
  const mine = ++gridSeq;
  let ids;
  try { ids = IN.pmids(normKnown(k.value), "the known studies"); } catch (e) { out.textContent = e.message; return; }
  if (!ids.length) { out.textContent = "Give the PubMed IDs of studies you know in step 2 first."; return; }
  if (ids.length > 100) { out.textContent = "Up to 100 known studies at a time (this has " + ids.length + ")."; return; }
  out.textContent = "Reading the records…";
  try {
    const info = await client().describe(ids);
    if (mine !== gridSeq) return;
    const g = KM.meshGrid(info, readLines().lines);
    gridRows = g.rows.slice(0, 30);
    const head = `<p class='mut'>${g.rows.length > 30 ? "The 30 most shared of " + g.rows.length + " headings. " : ""}${g.indexed} of ${g.total} known studies have MeSH headings` +
      (g.unindexed.length ? ` (no headings yet: PMID ${esc(g.unindexed.join(", "))}).` : ".") +
      (ids.length > g.total ? ` PubMed returned ${g.total} of the ${ids.length} IDs you gave.` : "") +
      " A heading counts as used only when your strategy names it exactly; a broader exploded heading may already cover it.</p>";
    out.innerHTML = !gridRows.length ? head : head + "<table class='mgrid'><tr><th scope='col'>Heading</th><th scope='col'>Known studies</th><th scope='col'>In your strategy</th></tr>" +
      gridRows.map((r, i) => `<tr><td>${esc(r.heading)}</td><td>${r.count} of ${g.indexed}</td><td>` +
        (r.inStrategy ? "Yes" : `<button type='button' data-mesh='gridadd' data-i='${i}'>Add exp ${esc(r.heading)}/</button>`) + "</td></tr>").join("") + "</table>";
  } catch (err) { if (mine === gridSeq) out.textContent = "Could not read the records: " + failText(err); }
}
document.addEventListener("click", (e) => {
  const b = e.target.closest && e.target.closest("[data-tool],[data-mesh]");
  if (!b) return;
  if (b.dataset.tool === "mesh") { findMesh(); return; }
  if (b.dataset.tool === "grid") { knownGrid(); return; }
  if (b.dataset.tool === "chase") { chaseKnown(); return; }
  const i = Number(b.dataset.i);
  let text = null;
  if (b.dataset.mesh === "heading" && meshHits[i]) text = MF.headingLine(meshHits[i].heading);
  else if (b.dataset.mesh === "words" && meshHits[i]) text = MF.wordsLine(meshHits[i].heading, meshHits[i].entry);
  else if (b.dataset.mesh === "gridadd" && gridRows[i]) text = MF.headingLine(gridRows[i].heading);
  if (!text) return;
  const r = B.addLine(readLines().lines, text);
  if (r.error) return showLines(r.error);
  setLines(r.lines);
});

// ---- Keep my work: a draft saved in this browser only when the box is ticked.
function draftStore() { try { return window.localStorage; } catch (e) { return null; } }
function keepDraft() {
  const tick = document.getElementById("keepdraft"), st = draftStore();
  const s = document.getElementById("s"), k = document.getElementById("k");
  if (tick && tick.checked && st && s && k && !DR.saveDraft(st, s.value, k.value)) {
    tick.checked = false;
    const m = document.getElementById("lmsg");
    if (m) m.textContent = "Could not keep your work in this browser (too long, or storage is blocked).";
  }
}
function restoreDraft() {
  const st = draftStore(), s = document.getElementById("s"), k = document.getElementById("k"), tick = document.getElementById("keepdraft");
  if (!st || !s || !k || !tick) return "";
  const d = DR.loadDraft(st);
  if (d) tick.checked = true;   // a draft exists, so the tick shows it
  if (!d || s.value.trim() || k.value.trim()) return "";   // never replace what is already in the boxes
  tick.checked = true;
  s.value = d.strategy; k.value = d.known;
  return "Restored the strategy you kept in this browser" + (d.saved ? " (" + d.saved.slice(0, 10) + ")" : "") + ". Untick Keep to forget it.";
}
document.addEventListener("change", (e) => {
  if (!e.target || e.target.id !== "keepdraft") return;
  const st = draftStore();
  if (!st) return;
  if (e.target.checked) keepDraft(); else DR.clearDraft(st);
});

async function countLines(lines) {
  const todo = T.translation(lines).filter((r) => r.query && !counted.has(r.query));
  if (!todo.length) return showLines("Every line is already counted.");
  if (todo.length > MAX_COUNT) return showLines(`Too many lines to count at once (${todo.length}; at most ${MAX_COUNT}). Use "Run the search" with the counts tick instead.`);
  counting = true; showLines("");
  const c = A.makeClient(A.fetchTransport(undefined, getKey), { polite: true, delay: pause() });
  let message = "";
  try {
    for (const r of todo) { counted.set(r.query, (await c.search(r.query))[0]); showLines(""); }
  } catch (err) { message = "Counting stopped: " + failText(err); }
  counting = false; showLines(message);
}
document.addEventListener("click", (e) => {
  const b = e.target.closest && e.target.closest("[data-act]");
  if (!b) return;
  const { lines } = readLines();
  if (b.dataset.act === "count") { if (!counting) countLines(lines); return; }
  if (b.dataset.act === "preview") { previewLine(Number(b.dataset.line), lines); return; }
  if (b.dataset.act === "undo") return stepHistory(past, future);
  if (b.dataset.act === "redo") return stepHistory(future, past);
  const ticked = [...document.querySelectorAll("#lines input[data-line]:checked")].map((c) => Number(c.dataset.line));
  let r;
  let note = "";
  if (b.dataset.act === "remove") r = B.removeLine(lines, Number(b.dataset.line));
  else if (b.dataset.act === "filter") {
    r = FL.withFilter(lines, b.dataset.id);
    if (r.note) note = `Added: ${r.note.name}. Source: ${r.note.source} (${r.note.url}). ${r.note.caveat}`;
  } else if (["humans", "english"].includes(b.dataset.act)) r = FL.withLimit(lines, b.dataset.act);
  else if (b.dataset.act === "years") r = FL.withLimit(lines, "years", document.getElementById("y1").value, document.getElementById("y2").value);
  else if (b.dataset.act === "add") r = B.addLine(lines, document.getElementById("newline").value);
  else r = B.addCombined(lines, ticked, b.dataset.act);
  if (r.error) return showLines(r.error);
  setLines(r.lines);
  if (note) showLines(note);
  const f = document.getElementById("newline"); if (f && b.dataset.act === "add") f.focus();
});

function save(reply) {
  const url = URL.createObjectURL(new Blob([reply.text], { type: "text/plain;charset=utf-8" }));
  const a = document.createElement("a");
  a.href = url; a.download = reply.name; document.body.appendChild(a); a.click(); a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 5000);
}

let runAbort = new AbortController();   // Cancel aborts the requests of the run it was pressed on
const client = (sig = runAbort.signal) => { return A.makeClient(A.fetchTransport(undefined, getKey, { getSignal: () => sig }), { polite: true, delay: pause() }); };
const registryClient = (sig = runAbort.signal) => { return A.makeRegistry(A.fetchGet(undefined, { getSignal: () => sig })); };
const later = () => new Promise((r) => setTimeout(r, 60));   // let the busy notice paint first
const fieldsOf = (formEl, submitter) => {
  const data = new FormData(formEl, submitter || undefined), out = {};
  for (const [k, v] of data.entries()) out[k] = String(v);
  return out;
};

function front(exampleId) {
  const topic = EXAMPLES.find((e) => e.id === exampleId);
  showShell("", topic ? { strategy: topic.lines.join("\n"), known: topic.included.join("\n") } : {});
}

// Known-study boxes: full-width and other digits become ASCII, and leading zeros go (PubMed returns 12345 for 0012345).
const MAX_LINES = 400;
function normKnown(text) {
  return String(text || "").normalize("NFKC").split(/\r?\n/).map((l) => l.replace(/^(\s*(?:PMID\s*:?\s*)?)0+(?=[0-9])/i, "$1")).join("\n");
}
function tooLong(text) {
  const n = String(text || "").split(/\r?\n/).filter((l) => l.trim()).length;
  return n > MAX_LINES ? `This strategy has ${n} lines; the page handles up to ${MAX_LINES} at a time.` : "";
}
let runId = 0, wasOff = new Set(), running = Promise.resolve();
const buttonsOutside = () => [...document.querySelectorAll("button")].filter((b) => !b.closest("#busy"));
function lock() { wasOff = new Set(buttonsOutside().filter((b) => b.disabled)); buttonsOutside().forEach((b) => (b.disabled = true)); }
function unlock() { buttonsOutside().forEach((b) => (b.disabled = wasOff.has(b))); }
async function post(path, f) {
  const shown = document.getElementById("busy");
  if (shown && shown.classList.contains("on")) return;   // a run is on screen: a second Ctrl+Enter must not queue another
  if (path !== "/translate") { const b = document.getElementById("busy"); if (b) b.classList.add("on"); }   // no dead-looking wait behind an earlier run
  const prev = running;
  let done;
  running = new Promise((r) => (done = r));
  try { await prev; return await postRun(path, f); } finally { done(); }
}
async function postRun(path, f) {
  f = { ...f, known: normKnown(f.known) };
  const long = tooLong(f.strategy);
  if (long) return showShell("<div class='card bad'><p class='big'>Too long</p><p>" + esc(long) + "</p></div>", { strategy: f.strategy || "", known: f.known });
  const terms = {};
  for (const n of TERM_NAMES) terms[n] = f[n] || "";
  const state = { strategy: f.strategy || "", known: f.known || "", counts: f.counts === "1", terms };
  if (path === "/translate") {
    const r = A.translateView(f.strategy || "", { terms });
    const shown = showShell(r.html, state);
    if (focusOn("#translation")) announce("Translation checked. It is shown below the strategy box.");
    else { focusOn("main .card.bad"); announce("The strategy could not be read. The reason is shown below the box."); }
    return shown;
  }
  const busy = document.getElementById("busy");
  const myRun = ++runId;
  const runSig = runAbort.signal;   // this run's own signal: a Cancel pressed before the first request still stops it
  if (busy) { busy.classList.add("on"); lock(); busy.focus(); announce("Searching. This takes about half a minute."); }
  await later();
  if (myRun !== runId) return;   // cancelled while the busy notice was painting: send nothing
  try {
    if (path === "/run") {
      const r = await A.runView(f.strategy || "", f.known || "", client(runSig), { counts: state.counts, terms, registry: registryClient(runSig) });
      if (myRun !== runId) return;
      const shown = r.html.startsWith("<!doctype") ? render(r.html) : showShell(r.html, state);
      // A whole document is a report; anything else here is a reason the search did not run.
      if (!r.html.startsWith("<!doctype") && showReason()) announce("The search could not be run. The reason is shown below the box.");
      else { focusHeading(); announce("The results are ready."); }
      return shown;
    }
    if (path === "/export") {
      const r = await A.exportRecords(f.strategy || "", f.format || "nbib", client(runSig));
      if (myRun !== runId) return;
      if (r.kind === "file") { save(r); if (busy) busy.classList.remove("on"); unlock(); return; }
      showShell(r.html, state);
      if (showReason()) announce("The download could not be made. The reason is shown below the box.");
      return;
    }
    front();
  } catch (e) {
    if (myRun !== runId) return;
    announce("The request failed. Your strategy is still in the box.");
    showShell("<div class='card bad'><p class='big'>Could not do that</p><p>" + esc(e && e.message || e) + "</p>" +
      "<p>Your strategy is still in the box. If PubMed did not answer, wait a minute and press Run again.</p></div>", state);
    focusOn("main .card.bad");
  }
}

document.addEventListener("click", (e) => {
  if (e.target.closest && e.target.closest("#cancelrun")) {
    runId++;
    runAbort.abort();
    runAbort = new AbortController();
    const b = document.getElementById("busy");
    if (b) b.classList.remove("on");
    unlock();
    focusOn("button[formaction='/run']");
    announce("Cancelled. Your strategy is still in the box.");
    return;
  }
  if (e.target.closest && e.target.closest("#theme")) { setTheme(currentTheme() === "dark" ? "light" : "dark"); return; }
  const a = e.target.closest && e.target.closest("a[href]");
  const href = a && a.getAttribute("href");
  if (!href || !href.startsWith("/")) return;
  e.preventDefault();
  const m = href.match(/example=([^&#]+)/);
  front(m ? decodeURIComponent(m[1]) : undefined);
});

document.addEventListener("submit", (e) => {
  e.preventDefault();
  const s = e.submitter;
  const action = ((s && s.getAttribute("formaction")) || e.target.getAttribute("action") || "/").split("#")[0];
  const fields = fieldsOf(e.target, s);
  post(action, fields).then(() => {
    const t = (s && s.getAttribute("formaction") || "").split("#")[1];
    const target = t && document.getElementById(t);
    if (target) target.scrollIntoView();
  });
});

front();
'''


def examples():
    topics = json.loads(EXAMPLES.read_text(encoding="utf-8"))["topics"]
    return [{"id": t["id"], "title": f"{t['id']}: {t['title']}", "lines": t["query_lines"],
             "included": t["included"]} for t in topics]


def build():
    code = bundle()
    script = code + SHELL.replace("__EXAMPLES__", json.dumps(examples(), ensure_ascii=False)
                                  .replace("</", "<\\/"))
    html = ("<!doctype html><html lang='en'><head><meta charset='utf-8'><meta name='viewport' "
            "content='width=device-width,initial-scale=1'><title>Synthesis Search</title></head>"
            "<body><p>Loading&hellip;</p><script>\n" + script.replace("</script", "<\\/script") +
            "\n</script></body></html>")
    OUT.parent.mkdir(exist_ok=True)
    BUNDLE_OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(html, encoding="utf-8")
    BUNDLE_OUT.write_text(code, encoding="utf-8")
    return OUT, len(html)


if __name__ == "__main__":
    path, size = build()
    print(f"wrote {path} ({size / 1024:.0f} KB)")
    sys.exit(0)
