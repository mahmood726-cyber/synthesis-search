"""Render an X-ray as one self-contained HTML page (no scripts, no outside files)."""
from html import escape

from . import lint, stats, suggest, words

CSS = """
button{background:var(--accent);color:var(--card);border:0;border-radius:8px;padding:9px 16px;
font:600 .95rem system-ui,sans-serif;cursor:pointer;margin:0 8px 6px 0}
:root{--bg:#f6f7f9;--card:#fff;--ink:#17202b;--mut:#5b6775;--line:#dde2e8;
--good:#0f7a4f;--bad:#b3261e;--warn:#8a5a00;--accent:#2357c6}
@media (prefers-color-scheme:dark){:root{--bg:#10151b;--card:#19212a;--ink:#e7ecf2;
--mut:#9aa7b5;--line:#2b3641;--good:#4cc38a;--bad:#ff8a80;--warn:#e5b454;--accent:#8ab0ff}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);
font:15px/1.55 system-ui,Segoe UI,Roboto,sans-serif}
main{max-width:960px;margin:0 auto;padding:24px 16px 64px}
h1{font-size:1.5rem;margin:0 0 4px}h2{font-size:1.1rem;margin:32px 0 10px}
p{margin:6px 0}.mut{color:var(--mut)}a{color:var(--accent)}
.tiles{display:grid;grid-template-columns:repeat(auto-fit,minmax(190px,1fr));gap:12px;margin:18px 0}
.tile,.card{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:14px 16px}
.tile b{display:block;font-size:1.7rem;line-height:1.2}.card{margin-bottom:10px}
.good{color:var(--good)}.bad{color:var(--bad)}.warn{color:var(--warn)}
.tag{display:inline-block;border:1px solid currentColor;border-radius:99px;padding:0 9px;
font-size:.8rem;margin:2px 4px 2px 0}
code{font:12.5px/1.5 ui-monospace,Consolas,monospace;overflow-wrap:anywhere}
.scroll{overflow-x:auto}table{width:100%;border-collapse:collapse;font-size:.92rem}
th,td{text-align:left;padding:7px 8px;border-bottom:1px solid var(--line);vertical-align:top}
td.n,th.n{text-align:right;white-space:nowrap}summary{cursor:pointer;font-weight:600}
"""


def _suggestions(r):
    found = suggest.headings(r)
    if not found:
        return ""
    out = ["<div class='card'><b>Subject headings you could consider</b>"]
    filters = words.trial_filters(r["strategy"])
    for number, stopped, items in found:
        studies = "1 known study" if stopped == 1 else f"{stopped} known studies"
        if number in filters:
            out.append(f"<p>Line {number} stops {studies}. It is a trial filter, so no headings or words are "
                       "suggested for it: a topic term added there lets any kind of study through. Read those "
                       "records to see why the filter does not catch them.</p>")
            continue
        if not items:
            out.append(f"<p>Line {number} stops {studies}. Their records carry no further subject heading "
                       "to suggest: look for words in the titles below.</p>")
            continue
        out.append(f"<p>Line {number} stops {studies}. Headings on those records that your strategy does "
                   "not name:</p><ul>" + "".join(
                       f"<li><code>{escape(line)}</code> on {count} of {stopped}</li>"
                       for line, count in items) + "</ul>")
    out.append("<p class='mut'>Nothing has been changed. Add a heading only if it means the same idea as that line: some belong to your other ideas. A search changed this way is fitted to the studies you listed, so test it on studies you held back. How many more records a heading brings is not known until you run it.</p></div>")
    return "".join(out)


def _words(r):
    out = []
    filters = words.trial_filters(r["strategy"])
    for number, stopped, forms, others in words.words(r):
        if number in filters or not (forms or others):
            continue
        out.append(f"<p>Line {number}</p>")
        for label, items in (("Other forms of a word in this line", forms),
                             ("Other words in their titles and keywords", others)):
            if items:
                out.append(f"<p class='mut'>{label}</p><ul>" + "".join(
                    f"<li><code>{escape(word)}.ti,ab.</code> on {count} of {stopped}</li>"
                    for word, count in items) + "</ul>")
    if not out:
        return ""
    return ("<div class='card'><b>Words you could consider</b><p class='mut'>Words on the missed records "
            "that your strategy does not search.</p>" + "".join(out) +
            "<p class='mut'>Nothing has been changed. Many of these will be noise: add a word only if it means "
            "the same idea as that line, then test on studies you held back.</p></div>")


def _link(pmid):
    p = escape(str(pmid))
    return f'<a href="https://pubmed.ncbi.nlm.nih.gov/{p}/" rel="noopener">PMID {p}</a>'


def _short(text, limit=220):
    return escape(text if len(text) <= limit else text[:limit] + " …")


def _range(interval):
    if not interval:
        return "nothing to measure"
    return f"95% interval {interval[0]:.0%} to {interval[1]:.0%}"


def _test_section(r):
    held = r.get("held_out")
    out = ["<h2>How much these numbers can bear</h2><div class='card caveat'>"]
    if not held and r["known"]["recall"] is None:
        return out[0] + ("<p>No known studies were given, so this search has not been tested. "
                         "The record count alone does not show whether it finds what it "
                         "should.</p></div>")
    if held:
        out.append(f"<p><b>Held-back studies: {held['found']} of {held['in_pubmed']} found.</b> "
                   f"{_range(held['interval'])}.</p>")
        if held["revealed"]:
            out.append("<p class='warn'>The missed ones are listed, so they can no longer test a "
                       "changed search: " + (", ".join(_link(p) for p in held["missed"]) or "none")
                       + "</p>")
        else:
            out.append("<p class='mut'>Which ones were missed is not shown. Every look at this "
                       "number followed by a change to the search weakens the test.</p>")
    else:
        out.append("<p class='mut'>No studies were held back, so this is a weak test: if any known study "
                   "helped write this search, finding it proves little.</p>")
    out.append(f"<p class='mut'>A short list of known studies leaves a wide range. For the lower end of the "
               f"range to reach 95%, at least {stats.needed_without_a_miss()} independent known studies must all "
               "be found. The range assumes the studies are independent, so it is a little optimistic.</p></div>")
    return "".join(out)


def _many(count, word):
    return f"{count} {word}{'' if count == 1 else 's'}"


def _line_counts(r):
    counts = (r.get("receipt") or {}).get("line_counts")
    if not counts:
        return ""
    rows = "".join(
        f"<tr><td>{c['line']}</td><td><code>{_short(r['strategy'][c['line'] - 1], 140)}</code>"
        f"</td><td class='n'>{'-' if c['records'] is None else format(c['records'], ',')}</td>"
        f"<td>{escape(c['note'])}</td></tr>" for c in counts)
    return ("<h2>Records for each line</h2><div class='card scroll'><table><tr><th>Line</th>"
            "<th>Strategy line</th><th class='n'>PubMed records</th><th></th></tr>"
            f"{rows}</table><p class='mut'>PubMed's counts today. Ovid's will differ: PubMed "
            "is searched differently and has newer records.</p></div>")


def render(r):
    known = r["known"]
    recall = known["recall"]
    out = ["<!doctype html><html lang='en'><head><meta charset='utf-8'>",
           "<meta name='viewport' content='width=device-width,initial-scale=1'>",
           "<meta http-equiv='Content-Security-Policy' content=\"default-src 'none'; "
           "style-src 'unsafe-inline'\">",
           f"<title>Search X-ray: {escape(r['title'])}</title><style>{CSS}</style></head><body><main>",
           f"<p class='mut'>Search X-ray · {escape(r['source'])} · {escape(r['run_at'])}</p>",
           f"<h1>{escape(r['title'])}</h1>"]
    if r["status"] != "complete":
        out.append(f"<p class='card bad'><b>Incomplete report.</b> {escape(r['incomplete_reason'])}"
                   "</p>")
    tone = "mut" if recall is None else "" if recall == 1 else "warn"
    shown = "no known studies" if recall is None else f"{len(known['found'])} of {known['in_pubmed']}"
    errors = sum(f["level"] == "error" for f in r["lint"])
    out.append(
        "<div class='tiles'>"
        f"<div class='tile'><span class='mut'>Records to screen (PubMed, not Ovid)</span><b>{r['records']:,}</b></div>"
        f"<div class='tile{' gap' if recall is None else ''}'><span class='mut'>Known studies "
        f"found</span><b class='{tone}'>{shown}</b>"
        f"<span class='mut'>{(_range(known.get('interval')) + (f' {len(known["not_in_pubmed"])} of the IDs you gave are not in PubMed and are left out of this count.' if known['not_in_pubmed'] else '')) if recall is not None else 'You gave no PubMed IDs in step 2, so this search has not been tested.'}</span></div>"
        f"<div class='tile{' gap' if recall is None else ''}'><span class='mut'>Known studies "
        "missed</span><b>"
        f"{'not tested' if recall is None else known['in_pubmed'] - len(known['found'])}</b></div>"
        f"<div class='tile'><span class='mut'>Strategy faults</span><b>"
        f"{'None found' if not r['lint'] else _many(errors, 'error') + ', ' + _many(len(r['lint']) - errors, 'warning')}"
        "</b></div></div>")
    out.append("<p class='mut'>Searched: PubMed only (not Embase, CENTRAL or Web of Science); lines written for another database were not run. \"Records to screen\" counts PubMed records matching this translation, which Ovid would not count the same way. A missed known study is a finding, not an error: it shows where the search or its translation differs from what the authors meant. Finding every known study does not show the search is complete: studies nobody knows about, and studies outside PubMed, are not counted.</p>")
    left_out = lint.unused(r["lint"])
    if left_out:
        out.append("<div class='card bad'><b>Part of this strategy was not searched.</b><p>The "
                   f"last line never uses line(s) {', '.join(map(str, left_out))}.</p></div>")
    joined = lint.joins(r["lint"])
    if joined:
        out.append("<div class='card'><b class='warn'>Check how the lines are joined.</b>" + "".join(
            f"<p>Line {f['line']} {escape(f['message'])}.</p>" for f in joined) + "</div>")
    losses = [n for n in r["notes"] if n["effect"] == "may lose records"]
    if losses:
        out.append("<div class='card bad'><b>This translation may lose records.</b>" + "".join(
            f"<p>line {n['line']}: {escape(n['text'])}</p>" for n in losses) + "</div>")
    out.append(_test_section(r))
    if known["not_in_pubmed"]:
        out.append("<p class='warn'>Not found in PubMed at all: "
                   + ", ".join(_link(p) for p in known["not_in_pubmed"]) + "</p>")


    if r.get("unrecognised"):
        out.append("<h2>Terms PubMed does not recognise</h2><div class='card'>"
                   "<p>These add nothing as written. Check the spelling or the current subject "
                   "heading.</p>" + "".join(
                       f"<span class='tag warn'><code>{escape(v)}</code></span>"
                       for v in r["unrecognised"])
                   + "".join(f"<p class='warn'>{escape(old)} was searched as the MeSH heading "
                             f"{escape(new)}. The figures here include that change.</p>"
                             for old, new in r.get("repaired_headings", {}).items())
                   + "</div>")

    out.append(_line_counts(r))
    out.append("<h2>Why studies were missed</h2>")
    if recall is None:
        out.append("<p class='card'>No known study in PubMed was given, so misses could not be "
                   "looked for.</p>")
    elif not r["missed"]:
        out.append("<p class='card'>No known study in PubMed was missed.</p>")
    texts = {b["line"]: b for b in r["blocks"]}
    out.append(_suggestions(r))
    out.append(_words(r))
    for study in r["missed"]:
        out.append(f"<div class='card'><b>{escape(study['title']) or 'Title unavailable'}</b>"
                   f"<p class='mut'>{escape(study['year'])} · {_link(study['pmid'])}</p>")
        if not study["blocked_by"]:
            out.append("<p class='warn'>No single condition explains this miss.</p>")
        for number in study["blocked_by"]:
            block = texts[number]
            verb = "Does not match" if block["wanted"] else "Removed by the exclusion in"
            out.append(f"<p><span class='tag bad'>{verb} line {number}</span> "
                       f"<code>{_short(block['text'])}</code></p>")
        if study["mesh"]:
            out.append("<p class='mut'>Indexed as: "
                       + "".join(f"<span class='tag'>{escape(m)}</span>" for m in study["mesh"])
                       + "</p>")
        out.append("</div>")

    out.append("<h2>What a record has to satisfy</h2>")
    for block in r["blocks"]:
        kind = "Must match" if block["wanted"] else "Excluded"
        lost = (f"<span class='tag bad'>stops {len(block['blocks'])} known</span>"
                if block["blocks"] else "")
        out.append(f"<div class='card'><b>{kind}: line {block['line']}</b> {lost}"
                   f"<p><code>{_short(block['text'])}</code></p>")
        if block["operands"]:
            out.append("<div class='scroll'><table><tr><th>Part</th><th>Terms</th>"
                       "<th class='n'>Records only it adds</th>"
                       "<th class='n'>Known studies only it finds</th></tr>")
            for op in sorted(block["operands"],
                             key=lambda o: (-len(o["known_only"]), -o["records_only"])):
                out.append(f"<tr><td>line {op['line']}</td><td><code>{_short(op['text'], 140)}</code>"
                           f"</td><td class='n'>{op['records_only']:,}</td>"
                           f"<td class='n'>{len(op['known_only'])}</td></tr>")
            out.append("</table></div><p class='mut'>A part that finds no known study can still be "
                       "the only route to an unknown one. Do not delete terms on this table alone.</p>")
        out.append("</div>")

    out.append("<h2>Strategy faults</h2>")
    if not r["lint"]:
        out.append("<p class='card'>No faults detected by the automatic checks.</p>")
    else:
        out.append("<div class='card'>" + "".join(
            f"<p><span class='tag {'bad' if f['level'] == 'error' else 'warn'}'>"
            f"{escape(f['level'])}</span> line {f['line']}: {escape(f['message'])}</p>"
            for f in r["lint"]) + "</div>")

    out.append("<h2>How the search was translated</h2>")
    out.append(f"<details class='card'><summary>{len(r['notes'])} places where PubMed differs"
               "</summary>" + "".join(
                   f"<p>line {n['line']} · <b>{escape(n['effect'])}</b> · {escape(n['text'])}</p>"
                   for n in r["notes"]) + "</details>")
    if r["pubmed_warnings"]:
        out.append(f"<details class='card'><summary>{len(r['pubmed_warnings'])} "
                   f"message{'' if len(r['pubmed_warnings']) == 1 else 's'} from PubMed (usually "
                   "routine, for example a note that a large result list was cut at 10,000)"
                   "</summary>" + "".join(
                       f"<p>{escape(w['kind'])}: <code>{escape(str(w['value']))}</code></p>"
                       for w in r["pubmed_warnings"]) + "</details>")
    out.append("<details class='card'><summary>Original strategy</summary><ol>" + "".join(
        f"<li><code>{escape(line)}</code></li>" for line in r["strategy"]) + "</ol></details>")
    out.append(f"<details class='card'><summary>Exact PubMed query</summary><p><code>"
               f"{escape(r['query'])}</code></p></details>")
    receipt = r.get("receipt")
    if receipt:
        database = receipt["database"]
        saved = (f"{len(receipt['result_ids']):,} PMIDs in this receipt"
                 if receipt["result_ids"] is not None
                 else "result list not saved (more than 10,000 records)")
        out.append(
            "<details class='card'><summary>Receipt</summary>"
            f"<p>PubMed build <code>{escape(database['build'] or 'not recorded')}</code>, last "
            f"updated {escape(database['last_update'] or 'not recorded')}</p><p>{saved}</p>"
            f"<p>Strategy <code>{escape(receipt['strategy_sha256'][:16])}</code> · query "
            f"<code>{escape(receipt['query_sha256'][:16])}</code> · results <code>"
            f"{escape((receipt['result_sha256'] or 'not recorded')[:16])}</code></p>"
            "</details>")
    out.append(f"<p class='mut'>{r['requests']} requests to PubMed. Source: National Library of "
               "Medicine. Results change as PubMed is updated.</p></main></body></html>")
    return "".join(out)
