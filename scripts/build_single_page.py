"""Build dist/allsearch-poc.html: AllSearch's own Python, run inside one web page.

PROOF OF CONCEPT. The page carries the package source (zipped, base64) and loads Pyodide
(Python compiled to WebAssembly) from a CDN on first use, so it needs the internet to start
and to search; it works from a double-clicked file. It does the Ovid-to-PubMed translation
(same code as the local server) and counts the result on PubMed from the browser. It does
not have the trial registers, Europe PMC, WHO import, CSV or receipts: those need the local
server.

    python scripts/build_single_page.py
"""
import base64
import io
import json
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

PYODIDE = "https://cdn.jsdelivr.net/pyodide/v0.26.4/full/"  # pinned version
OUT = ROOT / "dist" / "allsearch-poc.html"

BOOT = r'''
import io, sys, zipfile, base64, json, time, urllib.parse, urllib.error
zipfile.ZipFile(io.BytesIO(base64.b64decode(PKG_B64))).extractall("/pkg")
sys.path.insert(0, "/pkg")
from allsearch import web, eutils, ovid, headings, pubmed, inputs
from html import escape
from js import XMLHttpRequest

def xhr(endpoint, params, timeout=60):
    request = XMLHttpRequest.new()
    request.open("POST", eutils.BASE + endpoint, False)   # synchronous, as the package expects
    request.setRequestHeader("Content-Type", "application/x-www-form-urlencoded")
    request.send(urllib.parse.urlencode(params))
    if request.status != 200:
        raise urllib.error.HTTPError(eutils.BASE + endpoint, request.status, "error", None, None)
    return request.responseText.encode("utf-8")

def pause(seconds):
    end = time.time() + seconds
    while time.time() < end:
        pass

def prepared(text):
    lines = inputs.strategy_lines(text)      # the same preparation the local server does
    if len(lines) > web.MAX_LINES:
        raise ValueError("a strategy can have at most %d lines here" % web.MAX_LINES)
    return lines

def translate(text):
    lines = prepared(text)
    return (web.counts_note(inputs.counts_removed(text), inputs.notes_removed(text))
            + web.translation_view(lines))

def count(text):
    lines = ovid.parse(prepared(text))
    client = eutils.PubMed(transport=xhr, sleep=pause, polite=False)
    compiler, query, total, ids, mesh = headings.search(client, lines)
    return ("<div class='card'><p class='big'>%s records on PubMed</p>"
            "<p>Searched from this page, by your browser, with the translated query below. "
            "PubMed counts change daily.</p><pre style='white-space:pre-wrap'>%s</pre></div>"
            % (format(total, ","), escape(query)))
'''

HTML = r'''<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>AllSearch in one page</title>
<style>__CSS__
#out{margin-top:1rem} textarea{width:100%;min-height:12rem;font-family:monospace}
#status{color:#555;margin:.5rem 0}</style></head>
<body><main>
<h1>AllSearch in one page <small>(proof of concept)</small></h1>
<p>Paste an Ovid MEDLINE search strategy, one line per row. The translation runs in this page
with the same Python code as the local version, loaded from a CDN on first use (about 10 MB,
then cached). Counting on PubMed is done by your browser, straight to NCBI. Nothing you
type is sent anywhere else. No trial registers or Europe PMC here: use the local version
for those.</p>
<label for="s">Ovid strategy</label>
<textarea id="s" placeholder="1. exp Asthma/
2. salbutamol.ti,ab.
3. 1 and 2"></textarea>
<p><button id="t" disabled>Check the translation</button>
<button id="c" disabled>Count on PubMed</button></p>
<p id="status">Loading Python (first time takes a while)...</p>
<div id="out"></div>
</main>
<script src="__PYODIDE__pyodide.js"></script>
<script>
const PKG = "__PKG__";
let py;
const status = document.getElementById("status"), out = document.getElementById("out");
async function start() {
  py = await loadPyodide({indexURL: "__PYODIDE__"});
  py.globals.set("PKG_B64", PKG);
  await py.runPythonAsync(__BOOT__);
  status.textContent = "Ready.";
  document.getElementById("t").disabled = document.getElementById("c").disabled = false;
}
function run(fn) {
  return () => {
    const raw = document.getElementById("s").value;
    if (!raw.trim()) { status.textContent = "Paste a strategy first."; return; }
    status.textContent = "Working...";
    setTimeout(() => {
      try { out.innerHTML = py.globals.get(fn)(raw); status.textContent = "Done."; }
      catch (e) { out.innerHTML = ""; status.textContent = "Problem: " + String(e).split("\n").slice(-2).join(" "); }
    }, 30);
  };
}
document.getElementById("t").onclick = run("translate");
document.getElementById("c").onclick = run("count");
start().catch(e => { status.textContent = "Could not start Python: " + e; });
</script></body></html>
'''


def package_b64():
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for path in sorted((ROOT / "allsearch").glob("*.py")):
            archive.write(path, f"allsearch/{path.name}")
    return base64.b64encode(buffer.getvalue()).decode("ascii")


def build():
    from allsearch import web
    html = (HTML.replace("__CSS__", web.CSS).replace("__PYODIDE__", PYODIDE)
            .replace("__PKG__", package_b64()).replace("__BOOT__", json.dumps(BOOT)))
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(html, encoding="utf-8")
    return OUT, len(html)


if __name__ == "__main__":
    path, size = build()
    print(f"wrote {path} ({size / 1024:.0f} KB)")
