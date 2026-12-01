"""A local page for the by-hand half of the OpenAlex comparison. Offline.

OpenAlex translates Ovid strategies on its website only, so a person pastes each of the
twenty strategies there and copies back the query shown in the OQL tab. Run
scripts/openalex_sample.py first; then open data/raw/openalex/paste.html, and give the
file it saves to scripts/openalex_run.py.
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]

import openalex_sample  # noqa: E402

OUT = ROOT / "data" / "raw" / "openalex" / "paste.html"

PAGE = """<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>OpenAlex Paste Sheet</title>
<style>
body{font:16px/1.5 system-ui,sans-serif;max-width:60rem;margin:0 auto;padding:1rem;
background:#fff;color:#111}
section{border:1px solid #bbb;border-radius:6px;padding:1rem;margin:1rem 0}
section.done{border-color:#176b2c;border-width:3px}
textarea{width:100%;box-sizing:border-box;font:13px/1.4 ui-monospace,monospace}
button{font:inherit;padding:.4rem .9rem;margin:.25rem .5rem .25rem 0}
#bar{position:sticky;top:0;background:#fff;border-bottom:1px solid #bbb;padding:.5rem 0}
</style></head><body>
<h1>OpenAlex paste sheet</h1>
<ol>
<li>Press <b>Copy strategy</b>, paste it into the search box on
<a href="https://openalex.org/" target="_blank" rel="noopener">openalex.org</a>, press Enter.</li>
<li>If it translates, open the <b>OQL</b> tab, copy the whole query and paste it into the
first box. Do not edit it.</li>
<li>If it shows an error instead, tick <b>OpenAlex showed an error</b> and paste the
message into the second box.</li>
<li>When all are done, press <b>Save results file</b>.</li>
</ol>
<div id="bar"><span id="count" role="status"></span>
<button id="save">Save results file</button></div>
<main id="cards"></main>
<script type="application/json" id="data">__DATA__</script>
<script>
"use strict";
const topics = JSON.parse(document.getElementById("data").textContent);
const KEY = "allsearch-openalex-paste";
let saved = {};
try { saved = JSON.parse(localStorage.getItem(KEY)) || {}; } catch (e) {}

function status(row) {
  if (row.error) return "error";
  return (row.oql || "").trim() ? "translated" : "";
}
function make(tag, props, parent) {
  const node = Object.assign(document.createElement(tag), props || {});
  if (parent) parent.appendChild(node);
  return node;
}
function update() {
  let done = 0;
  topics.forEach(t => {
    const ready = status(saved[t.id] || {}) !== "";
    document.getElementById("s-" + t.id).classList.toggle("done", ready);
    if (ready) done++;
  });
  document.getElementById("count").textContent = done + " of " + topics.length + " done. ";
  try { localStorage.setItem(KEY, JSON.stringify(saved)); } catch (e) {}
}
topics.forEach((t, i) => {
  const card = make("section", {id: "s-" + t.id}, document.getElementById("cards"));
  make("h2", {textContent: (i + 1) + ". " + t.id}, card);
  const text = make("textarea", {value: t.text, rows: 5, readOnly: true}, card);
  text.setAttribute("aria-label", "Strategy " + t.id);
  const copy = make("button", {type: "button", textContent: "Copy strategy"}, card);
  copy.onclick = () => {
    const fallback = () => { text.select(); document.execCommand("copy"); };
    if (navigator.clipboard) navigator.clipboard.writeText(t.text).catch(fallback);
    else fallback();
    copy.textContent = "Copied";
  };
  const row = saved[t.id] = saved[t.id] || {};
  const box = (name, label, rows) => {
    const holder = make("label", {textContent: label}, card);
    const area = make("textarea", {rows: rows, value: row[name] || ""}, holder);
    area.oninput = () => { row[name] = area.value; update(); };
  };
  box("oql", "Query from the OQL tab", 4);
  const tick = make("label", {}, card);
  const check = make("input", {type: "checkbox", checked: !!row.error}, tick);
  tick.append(" OpenAlex showed an error");
  check.onchange = () => { row.error = check.checked; update(); };
  make("br", {}, card);
  box("message", "Error message, or any differences it listed (optional)", 2);
});
document.getElementById("save").onclick = () => {
  const out = {};
  topics.forEach(t => {
    const row = saved[t.id] || {};
    out[t.id] = {status: status(row), oql: (row.oql || "").trim(),
                 message: (row.message || "").trim()};
  });
  const link = make("a", {download: "openalex-pasted.json",
    href: URL.createObjectURL(new Blob([JSON.stringify(out, null, 1)],
                                       {type: "application/json"}))}, document.body);
  link.click();
  link.remove();
};
update();
</script></body></html>
"""


def numbered(lines):
    """The strategy as Ovid shows it, one numbered line each; kept if already numbered."""
    if all(re.match(rf"\s*{n}[.\s]\s*\S", line) for n, line in enumerate(lines, 1)):
        return "\n".join(lines)
    return "\n".join(f"{n}. {line}" for n, line in enumerate(lines, 1))


def page(rows):
    data = [{"id": r["id"], "text": numbered(r["lines"])} for r in rows]
    # "<" is escaped so that no strategy can close the script element it sits in.
    return PAGE.replace("__DATA__", json.dumps(data).replace("<", "\\u003c"))


def main():
    rows = json.loads(openalex_sample.OUT.read_text(encoding="utf-8"))
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(page(rows), encoding="utf-8", newline="\n")
    print(f"{len(rows)} strategies: {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
