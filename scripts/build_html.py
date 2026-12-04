"""Build app/allsearch.html: one file, no Python, no runtime, nothing to download.

The JavaScript port in js/ (checked against the Python by js/test_golden.mjs and
js/test_golden2.mjs) is bundled into the page together with a small shell: the form, the
routes and the download. It translates an Ovid MEDLINE strategy to PubMed, runs it on PubMed from
the browser (NCBI allows that), reports which known studies it misses, and saves the records. With
words in the "What to look for" boxes it also searches ClinicalTrials.gov (its API allows browser
requests) and groups the trials by their linked PubMed papers.
Not in this version: the other trial registers (ISRCTN, CTIS, the EU register), Europe PMC, WHO files,
the self-test page.

    python scripts/build_html.py        writes app/allsearch.html and dist/bundle.js
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
JS = ROOT / "js"
OUT = ROOT / "app" / "allsearch.html"   # tracked: the file people download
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
  "aria-hidden='true'>A</span>AllSearch</a><nav><a href='/'>Search</a>" +
  "<button type='button' class='theme' id='theme' aria-label='Switch between light and dark colours'>Theme</button></nav></div></header>";
const THEME_CSS = ".top .theme{margin:0 0 0 6px;padding:5px 12px;background:transparent;color:var(--mut);" +
  "border:1px solid var(--line);font-weight:500;font-size:.88rem}.top .theme:hover{background:var(--soft);opacity:1}";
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
const FOOT = "<p class='foot'>AllSearch runs in this page. Nothing you type is stored or sent anywhere " +
  "except to PubMed (NCBI), and to ClinicalTrials.gov if you type words for it, when you run a search. Early " +
  "test version: it does not replace a trained searcher.</p>";
const BUSY = "<div class='busy' id='busy' role='alertdialog' aria-label='Searching' tabindex='-1'><div " +
  "class='spin'></div><p><b>Searching&hellip;</b></p><p class='mut'>PubMed and the registry are asked politely, one request " +
  "at a time, so this takes about half a minute. Keep this tab open.</p><p><a href='/'>Cancel</a></p></div>";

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
    esc(strategy) + "</textarea></fieldset>" +
    "<fieldset><legend><span class='num'>2</span>Studies you know are relevant <span class='opt'>optional</span></legend>" +
    "<label for='k'>PubMed IDs (PMID: the number on a paper's PubMed page), one per row. They show which " +
    "known papers your search misses.</label><textarea id='k' name='known' rows='4'>\n" + esc(known) +
    "</textarea></fieldset>" + trialsFieldset(terms) +
    "<div class='actions'><label class='check'><input type='checkbox' name='counts' value='1'" +
    (counts ? " checked" : "") + ">Count the records for every line, to compare with Ovid (one more request " +
    "per line; slower)</label><button formaction='/run'>Run the search</button>" +
    "<button class='second' formaction='/translate#translation'>Check the translation</button>" +
    "<p class='mut'>Checking happens in this page. Running sends the strategy and the PubMed IDs to NCBI " +
    "(PubMed), and the words for the trial registers to ClinicalTrials.gov. Nothing is stored. It takes about " +
    "half a minute.</p></div></form>";
}

function shell(body, { strategy = "", known = "", counts = false, terms = {}, heading = "" } = {}) {
  const hero = !body ?
    "<section class='hero'><h1>Check an Ovid strategy and run it on PubMed</h1><p class='lede'>Paste an Ovid " +
    "MEDLINE strategy to see how each line translates, and run it on PubMed. Free, with no Embase and no paid " +
    "sources. This version searches PubMed and, if you give it words, ClinicalTrials.gov.</p><div class='chips'>" +
    "<span class='chip'>PubMed</span><span class='chip'>ClinicalTrials.gov</span></div><p class='mut'>Early test version: not yet reliable for every " +
    "strategy.</p></section>" + G.GUIDE_OPEN + chooser() :
    `<h1 class='pagehead'>${esc(heading || "Translation and checks")}</h1>` + chooser();
  const fixed = body.replace(/<th>/g, "<th scope='col'>");
  return "<!doctype html><html lang='en'><head><meta charset='utf-8'><meta name='viewport' " +
    "content='width=device-width,initial-scale=1'><title>AllSearch</title><style>" + G.CSS + THEME_CSS + "</style></head><body>" +
    HEADER + "<main>" + hero + form(strategy, known, counts, terms) + fixed + FOOT + "</main>" + BUSY + "</body></html>";
}

let started = false;
function render(html) {
  // A results report is a whole document; the other answers are the body for the shell.
  const cleaned = html.replace("<a href='/who'>WHO trial registers</a><a href='/scoreboard'>Self-test</a>", "");
  const doc = new DOMParser().parseFromString(cleaned, "text/html");
  const style = doc.head.querySelector("style");
  let tag = document.getElementById("page-style");
  if (!tag) { tag = document.createElement("style"); tag.id = "page-style"; document.head.appendChild(tag); }
  if (style) tag.textContent = style.textContent;
  document.title = doc.title || "AllSearch";
  document.body.innerHTML = doc.body.innerHTML;
  started = true;
}

function showShell(body, state) { render(shell(body, state)); }

function save(reply) {
  const url = URL.createObjectURL(new Blob([reply.text], { type: "text/plain;charset=utf-8" }));
  const a = document.createElement("a");
  a.href = url; a.download = reply.name; document.body.appendChild(a); a.click(); a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 5000);
}

const client = () => A.makeClient(A.fetchTransport(), { polite: true });
const registryClient = () => A.makeRegistry(A.fetchGet());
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

async function post(path, f) {
  const terms = {};
  for (const n of TERM_NAMES) terms[n] = f[n] || "";
  const state = { strategy: f.strategy || "", known: f.known || "", counts: f.counts === "1", terms };
  if (path === "/translate") {
    const r = A.translateView(f.strategy || "", { terms });
    return showShell(r.html, state);
  }
  const busy = document.getElementById("busy");
  if (busy) { busy.classList.add("on"); document.querySelectorAll("button").forEach((b) => (b.disabled = true)); }
  await later();
  try {
    if (path === "/run") {
      const r = await A.runView(f.strategy || "", f.known || "", client(), { counts: state.counts, terms, registry: registryClient() });
      return r.html.startsWith("<!doctype") ? render(r.html) : showShell(r.html, state);
    }
    if (path === "/export") {
      const r = await A.exportRecords(f.strategy || "", f.format || "nbib", client());
      if (r.kind === "file") { save(r); if (busy) busy.classList.remove("on"); document.querySelectorAll("button").forEach((b) => (b.disabled = false)); return; }
      return showShell(r.html, state);
    }
    front();
  } catch (e) {
    showShell("<div class='card bad'><p class='big'>Could not do that</p><p>" + esc(e && e.message || e) + "</p></div>", state);
  }
}

document.addEventListener("click", (e) => {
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
            "content='width=device-width,initial-scale=1'><title>AllSearch</title></head>"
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
