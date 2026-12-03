"""Build dist/app/: the whole tool as a static web folder that runs its own Python in the browser.

    python scripts/fetch_pyodide.py     (once: the pinned, checksummed Python-for-WebAssembly files)
    python scripts/build_app.py

dist/app/ holds index.html (the page), worker.js (runs Python in the background so the page
stays responsive), allsearch-pkg.zip (this package and the data its pages read) and pyodide/
(the runtime, bundled: no CDN). Put the folder on any static web host (GitHub Pages works) or
run `python -m http.server` inside it. It cannot be opened by double-clicking index.html:
a page opened from a file may not start a worker or load WebAssembly in Chrome.

Searches go from the browser straight to NCBI and the other services, which must allow
requests from a web page. The EU register and CTIS do not, and the page says so. The WHO
"capture" is not available (it reads a Downloads folder); dropping an export file works.
"""
import io
import json
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

OUT = ROOT / "dist" / "app"
DATA = ("data/benchmark/clef2019-intervention-dev.json", "reports/scoreboard.json",
        "reports/coverage.json", "reports/coverage-gaps.json")  # read by the pages

BOOT = r'''
import io, sys, time, zipfile, json, urllib.parse, urllib.error, urllib.request
from js import XMLHttpRequest

zipfile.ZipFile("/pkg.zip").extractall("/pkg")
sys.path.insert(0, "/pkg")

def _pause(seconds):                      # nothing to freeze here (a worker): wait by the clock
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

WORKER = r'''// Runs AllSearch's Python off the page, so the page stays usable during a search.
importScripts("pyodide/pyodide.js");
const BOOT = __BOOT__;
let pyodide, handleGet, handlePost;

const step = (text) => postMessage({progress: text});
const ready = (async () => {
  step("Starting Python...");
  pyodide = await loadPyodide({indexURL: new URL("pyodide/", self.location).href});
  step("Python started; reading AllSearch...");
  const pkg = new Uint8Array(await (await fetch("allsearch-pkg.zip")).arrayBuffer());
  pyodide.FS.writeFile("/pkg.zip", pkg);
  step("Loading AllSearch...");
  await pyodide.runPythonAsync(BOOT);
  handleGet = pyodide.globals.get("handle_get");
  handlePost = pyodide.globals.get("handle_post");
})();
ready.then(() => postMessage({ready: true}), e => postMessage({failed: String(e)}));

onmessage = async (event) => {
  const m = event.data;
  try {
    await ready;
    let out;
    if (m.op === "get") out = handleGet(m.path, m.query);
    else out = handlePost(m.path, m.fields, pyodide.toPy(m.files));
    postMessage({id: m.id, reply: JSON.parse(out)});
  } catch (e) {
    postMessage({id: m.id, error: String(e).split("\n").slice(-3).join(" ")});
  }
};
'''

INDEX = r'''<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>AllSearch</title>
<style id="page">body{font-family:system-ui,sans-serif;margin:2rem auto;max-width:40rem;padding:0 1rem}</style>
</head><body><main><h1>AllSearch</h1>
<p id="status">Loading Python (first time takes a few seconds, then it is cached)...</p></main>
<script>
const status = (t) => { const s = document.getElementById("status"); if (s) s.textContent = t; };
if (location.protocol === "file:") {
  status("This page cannot start from a file. Put this folder on a web host, or open a terminal " +
         "in it, run: python -m http.server  and visit http://localhost:8000/");
} else {
  const worker = new Worker("worker.js");
  const waiting = new Map();
  let next = 1, started = false;
  worker.onmessage = (e) => {
    const m = e.data;
    if (m.failed) { status("Could not start Python: " + m.failed); return; }
    if (m.progress) { status(m.progress); return; }
    if (m.ready) { started = true; get("/"); return; }
    const done = waiting.get(m.id); waiting.delete(m.id);
    if (done) done(m);
  };
  worker.onerror = (e) => status("Could not start Python: " + (e.message || "worker error"));
  const call = (msg, transfer) => new Promise(r => { const id = next++; waiting.set(id, r);
                                                      worker.postMessage({...msg, id}, transfer || []); });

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
    for (const code of scripts) {          // the page's own notice for a running search
      const s = document.createElement("script"); s.textContent = code; document.body.appendChild(s);
    }
    const target = hash && document.getElementById(hash);
    if (target) target.scrollIntoView(); else window.scrollTo(0, 0);
  }

  function problem(text) {
    show({kind: "html", body: "<!doctype html><html><head><title>AllSearch</title></head><body>" +
      "<main><h1>AllSearch</h1><p>" + String(text).replace(/[<>&]/g, "") + "</p>" +
      "<p><a href='/'>Back to the search</a></p></main></body></html>"});
  }

  async function get(path) {
    const [rest, hash] = path.split("#"), [p, q] = rest.split("?");
    const m = await call({op: "get", path: p, query: q || ""});
    if (m.error) problem(m.error); else show(m.reply, hash);
  }

  async function post(full, form, submitter) {
    const [path, hash] = full.split("#");
    const data = new FormData(form, submitter || undefined);
    const fields = {}, files = [], transfer = [];
    for (const [k, v] of data.entries()) {
      if (v instanceof File) {
        if (k === "upload" && v.size) {
          const bytes = new Uint8Array(await v.arrayBuffer());
          files.push({name: v.name, data: bytes}); transfer.push(bytes.buffer);
        }
      } else (fields[k] = fields[k] || []).push(v);
    }
    const m = await call({op: "post", path, fields: JSON.stringify(fields), files}, transfer);
    if (m.error) problem(m.error); else show(m.reply, hash);
  }

  document.addEventListener("click", e => {
    const a = e.target.closest && e.target.closest("a[href]");
    const href = a && a.getAttribute("href");
    if (href && href.startsWith("/")) { e.preventDefault(); if (started) get(href); }
  });

  document.addEventListener("submit", e => {
    e.preventDefault();
    if (!started) return;
    const form = e.target, s = e.submitter;
    const action = (s && s.getAttribute("formaction")) || form.getAttribute("action") || "/";
    if ((form.getAttribute("method") || "get").toLowerCase() === "post") post(action, form, s);
    else {
      const q = new URLSearchParams(new FormData(form, s || undefined)).toString();
      get(action + (q ? "?" + q : ""));
    }
  });
}
</script></body></html>
'''


def package_zip():
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for path in sorted((ROOT / "allsearch").glob("*.py")):
            archive.write(path, f"allsearch/{path.name}")
        for name in DATA:
            archive.write(ROOT / name, name)
    return buffer.getvalue()


def build(out=None):
    out = Path(out or OUT)
    out.mkdir(parents=True, exist_ok=True)
    (out / "index.html").write_text(INDEX, encoding="utf-8")
    (out / "worker.js").write_text(WORKER.replace("__BOOT__", json.dumps(BOOT)), encoding="utf-8")
    (out / "allsearch-pkg.zip").write_bytes(package_zip())
    return out


if __name__ == "__main__":
    folder = build()
    runtime = folder / "pyodide"
    if not (runtime / "pyodide.asm.wasm").exists():
        print("note: the Python runtime is not in", runtime, "- run scripts/fetch_pyodide.py first")
    total = sum(p.stat().st_size for p in folder.rglob("*") if p.is_file())
    print(f"wrote {folder} ({total / 1e6:.1f} MB in all)")
