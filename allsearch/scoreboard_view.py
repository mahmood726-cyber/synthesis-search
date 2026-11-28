"""The saved scoreboard (scripts/scoreboard.py) as a page section."""
import json
from html import escape

LABELS = {"translation": "Review strategy, translated by AllSearch (PubMed)",
          "pubmed_title": "Review title words (PubMed)",
          "europepmc_title": "Review title words (Europe PMC)"}


def _bar(label, share, text):
    width = max(0.0, min(1.0, share)) * 100
    return (f"<div class='row'><div>{escape(label)}</div><div class='track'><div class='fill' "
            f"style='width:{width:.1f}%'></div></div><div class='n'>{escape(text)}</div></div>")


def render(path):
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        totals = data["totals"]
        arms, included = totals["arms"], totals["included"]
        out = ["<h2>Scoreboard</h2>"]
        if not data["complete"]:
            out.append(f"<p class='card bad'><b>Incomplete run:</b> {data['not_finished']} "
                       "topic(s) are missing.</p>")
        out.append(f"<p class='mut'>{totals['topics']} Cochrane review topics, {included} studies "
                   f"those reviews included. Run {escape(data['run_at'])}.</p>"
                   "<div class='card'><p><b>Included studies found</b> (longer is better)</p>")
        out += [_bar(LABELS[n], arms[n]["share"] or 0,
                     f"{arms[n]['found']} of {included}") for n in LABELS]
        out.append("</div><div class='card'><p><b>Typical number of records to screen</b> "
                   "(median per topic; shorter is less work)</p>")
        most = max((arms[n]["median_records"] or 0) for n in LABELS) or 1
        out += [_bar(LABELS[n], (arms[n]["median_records"] or 0) / most,
                     f"{arms[n]['median_records'] or 0:,.0f}") for n in LABELS]
        out.append("</div>")
        rows = "".join(
            f"<tr><td>{escape(x['id'])}<br><span class='mut'>{escape(x['title'])}</span></td>"
            f"<td class='n'>{x['ours']}</td><td class='n'>{x['best_other']}</td>"
            f"<td class='n'>{x['included']}</td><td>{escape(x['why'])}</td></tr>"
            for x in totals["we_lose"])
        out.append(f"<h2>Where AllSearch loses ({len(totals['we_lose'])})</h2><p class='mut'>"
                   "Topics where it found fewer included studies than the original search.</p>"
                   "<div class='card scroll'><table><tr><th>Topic</th><th class='n'>AllSearch"
                   "</th><th class='n'>Best title search</th><th class='n'>Included</th>"
                   f"<th>Reason, if refused</th></tr>{rows}</table></div>")
    except (OSError, ValueError, KeyError, TypeError):
        return ("<h2>Scoreboard</h2><p class='card'>No readable scoreboard yet. Run "
                "<code>python scripts/scoreboard.py</code>.</p>")
    out.append("<div class='card warn'><b>What this cannot show.</b> Every included study is in "
               "MEDLINE, so it says nothing about what other sources add. The title searches are "
               "naive and compare two engines, not expert strategies. The translator was "
               "corrected on these topics, so its figure is optimistic. No other search tool "
               "has been tested.</div>")
    return "".join(out)
