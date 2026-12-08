"""The saved scoreboard (scripts/scoreboard.py) as a page section."""
import json
import math
import statistics
from html import escape

LABELS = {"translation": "Review strategy, translated by Synthesis Search (PubMed)",
          "pubmed_title": "Review title words (PubMed)",
          "europepmc_title": "Review title words (Europe PMC)"}


# The pass mark agreed before each unseen test (scripts/heldout.py).
PASS = {"median_share": 0.99, "topics_at_floor": 0.90, "translated": 0.80}
UNSEEN = (
    ("fidelity-heldout.json", "28 November 2026, treatment reviews",
     "Found afterwards: 2 of its 18 strategies had been seen before the run. The verdict "
     "is the same without them."),
    ("fidelity-dta.json", "29 November 2026, diagnostic-accuracy reviews", ""),
    ("fidelity-dta-sealed.json", "4 December 2026, diagnostic-accuracy reviews (sealed set)",
     "Passed its own pass mark, not the stricter scoring contract (22 of 33 topics pass all three); run before the "
     "publication-type fault was found on 5 December. Details: docs/dta-sealed-results.md and docs/contract-check.md. All three sets have now been looked at and cannot count as unseen again."))


def percent(share):
    """Rounded down, so that a share short of everything never reads as 100%."""
    return "100%" if share >= 1 else f"{math.floor(share * 10_000) / 100:.2f}%"


def _cell(text, met):
    return f"<td class='n'><span class='tag {'good' if met else 'bad'}'>{escape(text)}</span></td>"


def unseen(folder):
    """The scored tests on strategies the translator had not been built on."""
    rows, notes = [], []
    for name, label, note in UNSEEN:
        try:
            t = json.loads((folder / name).read_text(encoding="utf-8"))["totals"]
            done, total = int(t["measured"]), int(t["topics"])
            floor = round(t["share_of_topics_at_floor"] * done)
            median, lowest = float(t["median_share"]), float(t["lowest_share"])
            met = (median >= PASS["median_share"],
                   t["share_of_topics_at_floor"] >= PASS["topics_at_floor"],
                   done / total >= PASS["translated"])
        except (OSError, ValueError, KeyError, TypeError, ZeroDivisionError):
            rows.append(f"<tr><td>{escape(label)}</td><td colspan='5' class='bad'>Result could "
                        "not be read</td></tr>")
            continue
        verdict = "Passed" if all(met) else "Fell short"
        rows.append(f"<tr><td>{escape(label)}</td>" + _cell(f"{done} of {total}", met[2])
                    + _cell(f"{floor} of {done}", met[1]) + _cell(percent(median), met[0])
                    + f"<td class='n'>{percent(lowest)}</td><td><b>{verdict}</b></td></tr>")
        if note:
            notes.append(f"{label}: {note}")
        if lowest == 0:
            notes.append(f"{label}: one translation retrieved none of the original records "
                         "and gave no refusal.")
    return ("<h2>Tests on held-back strategies</h2><div class='card scroll'><table><tr><th>Test"
            "</th><th class='n'>Translated<br>(4 in 5 needed)</th><th class='n'>Kept 90%+ of "
            "original<br>(9 in 10 needed)</th><th class='n'>Median kept<br>(99% needed)</th>"
            "<th class='n'>Worst</th><th>Verdict</th></tr>" + "".join(rows) + "</table></div>"
            + "".join(f"<p class='warn'>{escape(n)}</p>" for n in notes)
            + "<p class='mut'>Each was run once. The translator has changed since; later "
              "figures on the same strategies are not a pass and are not shown here.</p>")


def _bar(label, share, text):
    width = max(0.0, min(1.0, share)) * 100
    return (f"<div class='row'><div>{escape(label)}</div><div class='track'><div class='fill' "
            f"style='width:{width:.1f}%'></div></div><div class='n'>{escape(text)}</div></div>")


def render(path):
    return unseen(path.parent) + _development(path)


def _development(path):
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        totals = data["totals"]
        arms, included = totals["arms"], totals["included"]
        out = ["<h2>Scoreboard on strategies the translator was corrected on</h2>"]
        original = [x["original_records"] for x in data.get("topics", [])
                    if x.get("status") == "run" and x.get("included")]
        if not data["complete"]:
            out.append(f"<p class='card bad'><b>Incomplete run:</b> {data['not_finished']} "
                       "topic(s) are missing.</p>")
        out.append(f"<p class='mut'>{totals['topics']} Cochrane review topics, {included} studies "
                   f"those reviews included. Run {escape(data['run_at'])}.</p>"
                   "<div class='card'><p><b>Included studies found</b> (longer is better)</p>")
        reference = "Original Ovid search (reference: found all, by construction)"
        if original:
            out.append(_bar(reference, 1, f"{included} of {included}"))
        out += [_bar(LABELS[n], arms[n]["share"] or 0,
                     f"{arms[n]['found']} of {included}") for n in LABELS]
        out.append("</div><div class='card'><p><b>Typical number of records to screen</b> "
                   "(median per topic; shorter is less work)</p>")
        typical = statistics.median(original) if original else 0
        most = max([(arms[n]["median_records"] or 0) for n in LABELS] + [typical]) or 1
        if original:
            out.append(_bar(reference, typical / most, f"{typical:,.0f}"))
        out += [_bar(LABELS[n], (arms[n]["median_records"] or 0) / most,
                     f"{arms[n]['median_records'] or 0:,.0f}") for n in LABELS]
        out.append("</div>")
        rows = "".join(
            f"<tr><td>{escape(x['id'])}<br><span class='mut'>{escape(x['title'])}</span></td>"
            f"<td class='n'>{x['ours']}</td><td class='n'>{x['best_other']}</td>"
            f"<td class='n'>{x['included']}</td><td>{escape(x['why'])}</td></tr>"
            for x in totals["we_lose"])
        out.append(f"<h2>Where Synthesis Search loses ({len(totals['we_lose'])})</h2><p class='mut'>"
                   "Topics where it found fewer included studies than the original search.</p>"
                   "<div class='card scroll'><table><tr><th>Topic</th><th class='n'>Synthesis Search"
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
