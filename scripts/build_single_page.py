"""Build dist/allsearch.html: the whole tool, its own Python, run inside one web page.

Pyodide (Python compiled to WebAssembly) is loaded from a CDN on first use (see PYODIDE; a
bundled copy is the next step), so the page needs the internet to start and to search. It
carries the package source (zipped, base64) and runs the same Pages code as the local server:
the same forms, translation view, results, record download and WHO file drop. Searches go from
the browser straight to NCBI and the other services, which must allow browser requests.

Not in this build: the WHO "capture" (it reads a Downloads folder a page cannot see) and any
register that does not allow browser requests (the EU register, CTIS and ISRCTN are expected
to fail and say so).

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
OUT = ROOT / "dist" / "allsearch.html"
DATA = ("data/benchmark/clef2019-intervention-dev.json", "reports/scoreboard.json",
        "reports/coverage.json", "reports/coverage-gaps.json")  # read by the pages

BOOT = r'''
import io, sys, time, zipfile, base64, json, urllib.parse, urllib.error, urllib.request
from js import XMLHttpRequest

zipfile.ZipFile(io.BytesIO(base64.b64decode(PKG_B64))).extractall("/pkg")
sys.path.insert(0, "/pkg")

def _pause(seconds):                      # a page cannot sleep: wait by looking at the clock
    end = time.time() + seconds
    while time.time() < end:
        pass
time.sleep = _pause

class _Response:
    def __init__(self, url, status, body, headers):
        self.url, self.status, self.code, self.headers = url, status, status, headers
        self._body = body
    def read(self, n=-1):
        if n is None or n < 0:
            data, self._body = self._body, b""
        else:
            data, self._body = self._body[:n], self._body[n:]
        return data
    def getcode(self): return self.status
    def geturl(self): return self.url
    def close(self): pass
    def __enter__(self): return self
    def __exit__(self, *exc): return False

def _headers(text):
    out = {}
    for line in text.strip().splitlines():
        if ":" in line:
            k, v = line.split(":", 1)
            out[k.strip().lower()] = v.strip()
    return out

def _urlopen(request, data=None, timeout=None, **ignored):
    """urllib's urlopen, done by the browser (synchronously, as the package expects)."""
    if isinstance(request, str):
        request = urllib.request.Request(request, data=data)
    url, body = request.full_url, request.data
    xhr = XMLHttpRequest.new()
    xhr.open(request.get_method(), url, False)
    xhr.overrideMimeType("text/plain; charset=utf-8")
    names = {k.lower() for k, _ in request.header_items()}
    for key, value in request.header_items():
        if key.lower() in ("user-agent", "host", "content-length", "accept-encoding", "connection"):
            continue                      # a browser sets these itself
        try:
            xhr.setRequestHeader(key, value)
        except Exception:
            pass
    if body is not None and "content-type" not in names:
        xhr.setRequestHeader("Content-Type", "application/x-www-form-urlencoded")
    try:
        xhr.send(body.decode("utf-8") if body is not None else None)
    except Exception as error:
        raise urllib.error.URLError("the browser could not reach %s: %s" % (url, error))
    status = int(xhr.status)
    if status == 0:
        raise urllib.error.URLError("the browser could not reach %s (offline, or that site does "
                                    "not allow requests from a web page)" % url)
    text = xhr.responseText.encode("utf-8")
    headers = _headers(xhr.getAllResponseHeaders())
    if status >= 400:
        raise urllib.error.HTTPError(url, status, "error", headers, io.BytesIO(text))
    return _Response(url, status, text, headers)

urllib.request.urlopen = _urlopen

from allsearch import web, forms
from urllib.parse import parse_qs

PAGES = web.Pages(web.State())

def _reply(reply):
    return json.dumps({"status": reply.status, "kind": reply.kind, "name": reply.name,
                       "body": reply.body})

def handle_get(path, query):
    return _reply(PAGES.get(path, parse_qs(query), None))

def handle_post(path, fields_json, files):
    fields = {k: list(v) for k, v in json.loads(fields_json).items()}
    items = files.to_py() if hasattr(files, "to_py") else files
    dropped = [(f["name"], bytes(f["data"])) for f in items]
    def read():
        if sum(len(v) for vs in fields.values() for v in vs) > web.MAX_BODY:
            raise OverflowError
        if sum(len(d) for _, d in dropped) > web.MAX_UPLOAD:
            raise OverflowError
        return fields, dropped
    return _reply(PAGES.post(path, read, big=bool(dropped)))
'''

HTML = r'''<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>AllSearch</title>
<style id="page">body{font-family:system-ui,sans-serif;margin:2rem auto;max-width:40rem;padding:0 1rem}</style>
</head><body><main><h1>AllSearch</h1>
<p id="status">Loading Python (first time takes a while, then it is cached)...</p></main>
<script src="__PYODIDE__pyodide.js"></script>
<script>
const PKG = "__PKG__";
let py, handleGet, handlePost;

function show(reply, hash) {
  if (reply.kind === "file") {
    const url = URL.createObjectURL(new Blob([reply.body], {type: "text/plain;charset=utf-8"}));
    const a = document.createElement("a");
    a.href = url; a.download = reply.name; document.body.appendChild(a); a.click(); a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 5000);
    return;
  }
  const doc = new DOMParser().parseFromString(reply.body, "text/html");
  const style = doc.head.querySelector("style");
  if (style) document.getElementById("page").textContent = style.textContent;
  document.title = doc.title || "AllSearch";
  const scripts = [...doc.body.querySelectorAll("script")].map(s => s.textContent);
  doc.body.querySelectorAll("script").forEach(s => s.remove());
  document.body.innerHTML = doc.body.innerHTML;
  for (const code of scripts) {            // the page's own notice for a running search
    const s = document.createElement("script"); s.textContent = code; document.body.appendChild(s);
  }
  const target = hash && document.getElementById(hash);
  if (target) target.scrollIntoView(); else window.scrollTo(0, 0);
}

const later = () => new Promise(r => setTimeout(r, 80));   // let the notice paint first

async function get(path) {
  await later();
  const [rest, hash] = path.split("#");
  const [p, q] = rest.split("?");
  show(JSON.parse(handleGet(p, q || "")), hash);
}

async function post(full, form, submitter) {
  const [path, hash] = full.split("#");
  const data = new FormData(form, submitter || undefined);
  const fields = {}, files = [];
  for (const [k, v] of data.entries()) {
    if (v instanceof File) {
      if (k === "upload" && v.size) files.push({name: v.name, data: new Uint8Array(await v.arrayBuffer())});
    } else (fields[k] = fields[k] || []).push(v);
  }
  await later();
  show(JSON.parse(handlePost(path, JSON.stringify(fields), py.toPy(files))), hash);
}

document.addEventListener("click", e => {
  const a = e.target.closest && e.target.closest("a[href]");
  const href = a && a.getAttribute("href");
  if (href && href.startsWith("/")) { e.preventDefault(); get(href); }
});

document.addEventListener("submit", e => {
  e.preventDefault();
  const form = e.target, s = e.submitter;
  const action = (s && s.getAttribute("formaction")) || form.getAttribute("action") || "/";
  if ((form.getAttribute("method") || "get").toLowerCase() === "post") post(action, form, s);
  else {
    const q = new URLSearchParams(new FormData(form, s || undefined)).toString();
    get(action + (q ? "?" + q : ""));
  }
});

async function start() {
  py = await loadPyodide({indexURL: "__PYODIDE__"});
  py.globals.set("PKG_B64", PKG);
  await py.runPythonAsync(__BOOT__);
  handleGet = py.globals.get("handle_get"); handlePost = py.globals.get("handle_post");
  get("/");
}
start().catch(e => { document.getElementById("status").textContent = "Could not start: " + e; });
</script></body></html>
'''


def package_b64():
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for path in sorted((ROOT / "allsearch").glob("*.py")):
            archive.write(path, f"allsearch/{path.name}")
        for name in DATA:
            archive.write(ROOT / name, name)
    return base64.b64encode(buffer.getvalue()).decode("ascii")


def build():
    html = (HTML.replace("__PYODIDE__", PYODIDE).replace("__PKG__", package_b64())
            .replace("__BOOT__", json.dumps(BOOT)))
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(html, encoding="utf-8")
    return OUT, len(html)


if __name__ == "__main__":
    path, size = build()
    print(f"wrote {path} ({size / 1024:.0f} KB)")
