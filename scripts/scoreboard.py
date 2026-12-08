"""How many known included studies does each way of searching find, and at what cost?

Arms, fixed before the first run:
  translation     the review's own Ovid strategy, translated by Synthesis Search, on PubMed
  pubmed_title    every content word of the review title, joined by AND, on PubMed
  europepmc_title the same words, on Europe PMC
A refused strategy counts as finding nothing. The reference row is the original
Ovid search, which found every included study by construction.

Limits: every included study here is in the original MEDLINE result, so this cannot
show what other sources add. The title arms are naive searches, not expert ones; they
compare the two engines with each other, not with a written strategy. The translator
was corrected on these topics. Record counts are as of the run date.

Rows are saved topic by topic; a rerun reuses topics whose queries are unchanged.
"""
import argparse
import datetime as dt
import json
import re
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]

import fidelity  # noqa: E402  (scripts/fidelity.py)
from allsearch import eutils, europepmc, headings, ovid, pubmed, stats  # noqa: E402

TOPIC_FILES = ("clef2019-intervention-dev.json", "clef2019-intervention-heldout.json")
OUT = ROOT / "reports" / "scoreboard.json"
PAGE = ROOT / "docs" / "scoreboard.md"
ARMS = {"translation": "Review strategy, translated by Synthesis Search (PubMed)",
        "pubmed_title": "Review title words (PubMed)",
        "europepmc_title": "Review title words (Europe PMC)"}
STOPWORDS = frozenset(
    "a an and are as at be by during for from in is of on or other than the their to "
    "use using versus vs with without after".split())


def title_query(title):
    words = [w for w in re.findall(r"[A-Za-z0-9]+", title.lower())
             if len(w) > 1 and w not in STOPWORDS]
    if not words:
        raise ValueError(f"no searchable words in the title {title!r}")
    return " AND ".join(dict.fromkeys(words))


def translation_arm(client, topic, included):
    try:
        lines = ovid.parse(topic["query_lines"])
        _, query, records, _, _ = headings.search(client, lines)
    except (pubmed.Untranslatable, ovid.StrategyError) as error:
        return {"status": "refused", "reason": str(error), "found": [], "records": None}
    found = client.matching(query, sorted(included, key=int))
    return {"status": "run", "records": records, "found": sorted(found, key=int)}


def measure(topic, client, other):
    """One topic: the included studies each arm finds."""
    present = client.matching(None, sorted(topic["included"], key=int))
    words = title_query(topic["title"])
    arms = {"translation": translation_arm(client, topic, present)}
    records, _ = client.search(words)
    found = client.matching(words, sorted(present, key=int))
    arms["pubmed_title"] = {"status": "run", "records": records,
                            "found": sorted(found, key=int)}
    total = other.search(words, size=1)["total"]
    held = other.matching(None, sorted(present, key=int))
    found = other.matching(words, sorted(held, key=int))
    arms["europepmc_title"] = {"status": "run", "records": total,
                               "found": sorted(found, key=int), "holds": len(held)}
    return {"id": topic["id"], "title": topic["title"], "status": "run",
            "key": key(topic), "words": words, "included": len(present),
            "original_records": topic["original_result_count"], "arms": arms}


def key(topic):
    """Changes when the topic, or what the translator makes of it, changes."""
    try:
        query = pubmed.translate(topic["query_lines"])[0]
    except (pubmed.Untranslatable, ovid.StrategyError) as error:
        query = f"refused: {error}"
    return stats.digest([topic["title"], query, *sorted(topic["included"])])


def totals(rows):
    """Per arm, over topics that have at least one included study in PubMed."""
    scored = [r for r in rows if r["status"] == "run" and r["included"]]
    included = sum(r["included"] for r in scored)
    out = {"topics": len(scored), "included": included, "arms": {}}
    for name in ARMS:
        arms = [(r["arms"][name], r["included"]) for r in scored]
        found = sum(len(a["found"]) for a, _ in arms)
        records = [a["records"] for a, _ in arms if a["records"] is not None]
        interval = stats.exact_interval(found, included)
        out["arms"][name] = {
            "searched": sum(a["status"] == "run" for a, _ in arms),
            "found": found,
            "share": found / included if included else None,
            "interval": list(interval) if interval else None,
            "median_topic_share":
                statistics.median(len(a["found"]) / n for a, n in arms) if arms else None,
            "topics_complete": sum(len(a["found"]) == n for a, n in arms),
            "median_records": statistics.median(records) if records else None,
        }
    losses = []
    for r in scored:
        ours = len(r["arms"]["translation"]["found"])
        best = max(len(r["arms"][n]["found"]) for n in ARMS if n != "translation")
        if ours < r["included"]:  # the original search found them all
            losses.append({"id": r["id"], "title": r["title"], "ours": ours, "best_other": best,
                           "included": r["included"],
                           "why": r["arms"]["translation"].get("reason", "")})
    out["we_lose"] = losses
    return out


def markdown(result):
    t = result["totals"]
    lines = ["# Scoreboard", "",
             f"Run {result['run_at']}. Made by `scripts/scoreboard.py`; numbers in "
             "`reports/scoreboard.json`. Code: "
             f"{result.get('code_commit', 'not recorded')}. Topics whose translation had not "
             "changed are reused from earlier runs.", "",
             "These strategies were used to correct the translator. For the tests on unseen "
             "ones: two tests fell short ([heldout-results.md](heldout-results.md), "
             "[dta-results.md](dta-results.md)) and a third passed ([dta-sealed-results.md]"
             "(dta-sealed-results.md)). All three sets have since been looked at and can no longer "
             "count as unseen.", "",
             f"{t['topics']} Cochrane review topics (CLEF TAR 2019), {t['included']} included "
             "studies in PubMed.", "",
             "| Way of searching | Searched | Included studies found (of those in the original Ovid result) | Share (95% interval) "
             "| Topics with all found | Median records |", "|---|---|---|---|---|---|",
             f"| Original Ovid search (reference, by construction) | {t['topics']} | "
             f"{t['included']} | 1.000 | {t['topics']} | "
             f"{statistics.median(r['original_records'] for r in result['topics'] if r['status'] == 'run' and r['included']):,.0f} |"]
    for name, label in ARMS.items():
        a = t["arms"][name]
        low, high = a["interval"]
        lines.append(f"| {label} | {a['searched']} | {a['found']} | {a['share']:.3f} "
                     f"({low:.3f} to {high:.3f}) | {a['topics_complete']} | "
                     f"{a['median_records']:,.0f} |")
    lines += ["", "## Where Synthesis Search loses", "",
              "Topics where it found fewer included studies than the original search did.", ""]
    if t["we_lose"]:
        lines += ["| Topic | Synthesis Search | Best title search | Included | Reason, if refused |",
                  "|---|---|---|---|---|"]
        lines += [f"| {x['id']} | {x['ours']} | {x['best_other']} | {x['included']} | "
                  f"{x['why']} |" for x in t["we_lose"]]
    else:
        lines.append("No topic where Synthesis Search missed an included study.")
    lines += ["", "## What this cannot show", "",
              "- Every included study lies in the original MEDLINE result, so nothing here "
              "shows what registries, Europe PMC or other sources add.",
              "- The title searches are naive. They compare two engines on the same words; "
              "an expert searching either would do better.",
              "- The translator was corrected using these topics. These are development "
              "figures, not an unseen test.",
              "- Record counts include records added since the original searches.",
              "- Intervals treat studies as independent; they cluster within topics.",
              "- No other search tool has been tested.", ""]
    return "\n".join(lines)


def run(topics, client, other, out):
    earlier = {}
    if out.exists():
        saved = json.loads(out.read_text(encoding="utf-8"))
        earlier = {r["id"]: r for r in saved["topics"] if r["status"] == "run"}
    rows, stopped = [], ""
    for topic in topics:
        old = earlier.get(topic["id"])
        if old and old["key"] == key(topic):
            rows.append(old)
            continue
        if stopped:
            continue
        try:
            rows.append(measure(topic, client, other))
        except eutils.BudgetExhausted as error:
            stopped = str(error)
            continue
        except (eutils.PubMedError, europepmc.EuropePMCError, ValueError) as error:
            rows.append({"id": topic["id"], "title": topic["title"], "status": "failed",
                         "reason": str(error)})
        print(topic["id"], rows[-1]["status"], {
            n: len(a["found"]) for n, a in rows[-1].get("arms", {}).items()}, flush=True)
        _save(out, rows, topics, stopped)
    return _save(out, rows, topics, stopped)


def _save(out, rows, topics, stopped):
    done = sum(r["status"] == "run" for r in rows)
    result = {"run_at": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
              "complete": done == len(topics), "not_finished": len(topics) - done,
              "stopped": stopped, "code_commit": fidelity.code_commit(),
              "totals": totals(rows), "topics": rows}
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8", newline="\n")
    return result


def load_topics(folder=ROOT / "data" / "benchmark"):
    topics = {}
    for name in TOPIC_FILES:
        for topic in json.loads((folder / name).read_text(encoding="utf-8"))["topics"]:
            topics.setdefault(topic["id"], topic)
    return list(topics.values())


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--budget", type=int, default=900,
                        help="PubMed requests; over 100 only runs off-peak (NCBI policy)")
    args = parser.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    try:
        result = run(load_topics(), eutils.PubMed(budget=args.budget), europepmc.EuropePMC(), OUT)
    except (ValueError, RuntimeError, OSError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    if not result["complete"]:
        print(f"incomplete: {result['not_finished']} topic(s) left. {result['stopped']}")
        return 1
    PAGE.write_text(markdown(result), encoding="utf-8", newline="\n")
    print(json.dumps(result["totals"]["arms"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
