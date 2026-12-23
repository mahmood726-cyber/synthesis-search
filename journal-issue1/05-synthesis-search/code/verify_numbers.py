"""Check every number in ../manuscript.md (the reference list excepted) against a saved source.

    python -X utf8 verify_numbers.py <path to a clone of synthesis-search>

Read-only: it reads saved JSON and Markdown files and the git history. No request is made and no code of the
repository is run. Exit code 0 only with 0 mismatches.

Three kinds of evidence:
  claim   a phrase or table row built here from saved result files; it must occur in the paper exactly
  record  a phrase whose numbers exist only in a written record; it must occur in the paper and the stated
          pattern must occur in that record
  git     commit identifiers must exist in the clone; dates must match a commit date or a date in docs/
Any other group of digits left in the paper is a mismatch. Numbers written as words are checked only where a
claim contains them. The reference list is checked by verify_references.py.
"""
import json
import math
import re
import statistics
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PAPER = HERE.parent
REPO = Path(sys.argv[1])
sys.dont_write_bytecode = True

FULL = (PAPER / "manuscript.md").read_text(encoding="utf-8")
TEXT = re.sub(r"(?s)\n## References\n.*?(?=\n## Appendix 1)", "\n", FULL)
MASK = [False] * len(TEXT)
BAD, N = [], {"claim": 0, "record": 0, "git": 0}


def mark(phrase):
    hits = [m.start() for m in re.finditer(re.escape(phrase), TEXT)]
    for h in hits:
        MASK[h:h + len(phrase)] = [True] * len(phrase)
    return bool(hits)


def c(phrase):
    N["claim"] += 1
    if not mark(phrase):
        BAD.append(f"claim not in paper: {phrase!r}")


def rec(phrase, source, *patterns):
    N["record"] += 1
    if not mark(phrase):
        BAD.append(f"record phrase not in paper: {phrase!r}")
    path = source if isinstance(source, Path) else REPO / source
    body = " ".join(path.read_text(encoding="utf-8", errors="replace").split())
    for p in patterns:
        if not re.search(p, body):
            BAD.append(f"{path.name} lacks {p!r} (for {phrase!r})")


def must(ok, what):
    if not ok:
        BAD.append("source check failed: " + what)


def load(name):
    return json.loads((REPO / name).read_text(encoding="utf-8"))


def git(*args):
    return subprocess.run(["git", "-C", str(REPO), *args], capture_output=True, text=True, encoding="utf-8")


def cp(k, n):
    """Exact (Clopper-Pearson) 95% interval, by bisection."""
    def tail(p, a, b):
        return math.fsum(math.comb(n, i) * p ** i * (1 - p) ** (n - i) for i in range(a, b + 1))

    def solve(f, target):
        lo, hi = 0.0, 1.0
        for _ in range(60):
            mid = (lo + hi) / 2
            lo, hi = (mid, hi) if f(mid) < target else (lo, mid)
        return lo
    low = 0.0 if k == 0 else solve(lambda p: tail(p, k, n), 0.025)
    high = 1.0 if k == n else solve(lambda p: -tail(p, 0, k), -0.025)
    return low, high


def need(n):
    return next(k for k in range(n + 1) if cp(k, n)[0] > 0.70)


def pc(x, d=0):
    return f"{100 * x:.{d}f}%"


# ---------------------------------------------------------------- held-back translator tests
def test(report, bench, left):
    d = load("reports/" + report)["topics"]
    listed = {t["id"]: len(t["included"]) for t in load("data/benchmark/" + bench)["topics"]}
    ran = [t for t in d if t["status"] == "run"]
    share = [t["share"] for t in ran]
    wid = [t["widening"] for t in ran]
    n = len(d)
    p3 = sum(t["share"] >= 0.99 and t["widening"] <= 2 for t in ran)
    found = sum(t["included_found"] for t in ran)
    inpm = sum(t["included"] for t in ran)
    missed = sum(listed[t["id"]] for t in d if t["status"] != "run")
    total = load("reports/" + report)["totals"]["pooled_share"]
    return dict(n=n, tr=len(ran), p3=p3, ci=cp(p3, n), need=need(n), left=left, median=statistics.median(share),
                low=min(share), ge90=sum(s >= 0.9 for s in share), pooled=total, wmed=statistics.median(wid),
                wmax=max(wid), over2=sum(w > 2 for w in wid), under99=sum(s < 0.99 for s in share),
                found=found, inpm=inpm, all=inpm + missed, missed=missed)


T = [test("fidelity-heldout.json", "clef2019-intervention-heldout.json", 0),
     test("fidelity-dta.json", "clef2019-dta-heldout.json", 8),
     test("fidelity-dta-sealed.json", "clef2019-dta-sealed.json", 6)]
T1, T2, T3 = T


def row(label, f):
    cells = [f(t) for t in T]
    c(f"| {label} | " + " | ".join(cells) + " |")


c("| Topics meeting all three contract topic conditions (needed under the contract's rule) | "
  f"{T1['p3']} of {T1['n']} ({T1['need']} of {T1['n']}) | {T2['p3']} of {T2['n']} ({T2['need']} of {T2['n']}) | "
  f"**{T3['p3']} of {T3['n']} ({T3['need']} of {T3['n']})** |")
c("| Same, with PubMed-syntax topics counted as failures (needed) | not recorded | "
  + " | ".join(f"{t['p3']} of {t['n'] + t['left']} ({need(t['n'] + t['left'])} of {t['n'] + t['left']})" for t in (T2, T3)) + " |")
row("Exact 95% interval for the share meeting all conditions", lambda t: f"{t['ci'][0]:.2f} to {t['ci'][1]:.2f}")
row("Translated topics returning more than twice the original records", lambda t: f"{t['over2']} of {t['tr']}")
row("Median widening (largest)", lambda t: f"{t['wmed']:.2f} ({t['wmax']:.1f})")
row("Translated topics under 99% of original records", lambda t: f"{t['under99']} of {t['tr']}")
c(f"| Eligible topics | {T1['n']} | {T2['n']} ({T2['left']} more in PubMed syntax) | {T3['n']} ({T3['left']} more in PubMed syntax) |")
row("Translated", lambda t: f"{t['tr']}")
c(f"| Median share of original records | {T1['median']:.3f} | {T2['median']:.4f} | {T3['median']:.3f} |")
row("Translated topics at 0.90 or above", lambda t: f"{t['ge90']} of {t['tr']}")
row("Lowest share", lambda t: f"{t['low']:.3f}")
c(f"| Pooled share of original records | {T1['pooled']:.3f} | {T2['pooled']:.3f} | {T3['pooled']:.4f} |")
row("Included studies retrieved, translated topics only", lambda t: f"{t['found']} of {t['inpm']}")
row("Included studies retrieved, refused topics counted as missed (R)", lambda t: f"{t['found']} of {t['all']}")
c("| Translator commit | 774990a | 265b2b4 | cb94b2c |")

# abstract and text built from the same values
c(f"{T3['p3']} of {T3['n']} strategies passed where {T3['need']} were needed (exact 95% interval for the share passing {T3['ci'][0]:.2f} to {T3['ci'][1]:.2f})")
c(f"included studies in the three tests. Some translations returned more than twice as many records as the original (at most {max(t['wmax'] for t in T):.0f} times)")
c(f"the tool found {T1['found']} of {T1['all']}, {T2['found']} of {T2['all']} and {T3['found']} of {T3['all']} included studies")
c(f"**Test 3 fails the scoring contract agreed for it**: {T3['p3']} of {T3['n']} topics met the three conditions, against {T3['need']} of {T3['n']} needed")
c(f"gives {T3['p3']} of {T3['n'] + T3['left']}, against {need(T3['n'] + T3['left'])} needed")
c("Seven translated topics returned more than twice the original records and four were refused.")
must(T3["over2"] == 7 and T3["n"] - T3["tr"] == 4 and T3["under99"] == 0, "seven, four, none")
c("No translated topic lost more than 1% of records.")
c(f"a search returning more than twice as many records as the original, and up to {max(t['wmax'] for t in T):.0f} times as many,")
c(f"{T3['p3']} of {T3['n']} topics met the contract's topic conditions where {T3['need']} were needed")
c(f"(median share {T1['median']:.1f} in tests 1 and 3 and {T2['median']:.4f} in test 2), but the tested versions refused "
  f"{pc(1 - T3['tr'] / T3['n'])} to {pc(1 - T1['tr'] / T1['n'])} of strategies "
  f"({T3['n'] - T3['tr']} of {T3['n']} in test 3, {T2['n'] - T2['tr']} of {T2['n']} in test 2 and {T1['n'] - T1['tr']} of {T1['n']} in test 1)")
c(f"the refused-topic counts ({T1['missed']}, {T2['missed']} and {T3['missed']})")
c(f"Strategies translated: {T1['tr']} of {T1['n']}, {T2['tr']} of {T2['n']}, {T3['tr']} of {T3['n']}. Meeting all three contract topic conditions: "
  f"{T1['p3']} of {T1['n']}, {T2['p3']} of {T2['n']}, {T3['p3']} of {T3['n']}. Included studies found, counting refused topics as missed: "
  f"{T1['found']} of {T1['all']}, {T2['found']} of {T2['all']}, {T3['found']} of {T3['all']}.")

# ---------------------------------------------------------------- planted mistakes
first = load("reports/seeded-static.json")
full = load("reports/seeded-search.json")
key = lambda r: (r["id"], r["kind"])
orig = {key(r): r for r in first["rows"]}
rows = full["rows"]
must(first["code_commit"] == "ceca6fa" and full["code_commit"] == "48dab96", "commits of the two runs")
must(full["date"].startswith("2026-12-12") and not full["failed"], "searched run date and failures")
must(set(orig) == {key(r) for r in rows} and all(orig[key(r)]["after"] == r["after"] for r in rows), "same planted mistakes in both files")
must(all("lost" in r for r in rows), "every planted mistake searched")

warned0 = lambda r: orig[key(r)]["static"] == "warned"
NAMES = [("or_to_and", "OR changed to AND"), ("line_wrong", "A wrong earlier line number"),
         ("spelling_word", "Two letters swapped in a text word"), ("explode_dropped", "Explosion dropped"),
         ("truncation_dropped", "Truncation dropped"), ("line_left_out", "A line number left out"),
         ("spelling_heading", "Two letters swapped in a subject heading"), ("title_only", "Narrowed to title only"),
         ("term_left_out", "One alternative left out of an OR"), ("and_to_or", "AND changed to OR"),
         ("term_repeated", "A term written twice (harmless)")]


def tally(group):
    h = [r for r in group if r["lost"]]
    silent = [r for r in h if r["static"] != "warned"]
    return [len(group), len(h), sum(map(warned0, h)), sum(r["static"] == "warned" for r in h),
            sum(bool(r["unrecognised"]) for r in silent), sum(not r["unrecognised"] for r in silent)]


K = {k: [r for r in rows if r["kind"] == k] for k, _ in NAMES}
for k, label in NAMES:
    c(f"| {label} | " + " | ".join(map(str, tally(K[k]))) + " |")
planted, harm, w0, w1, said, neither = tally(rows)
c("| **All kinds** | " + " | ".join(f"**{v}**" for v in (planted, harm, w0, w1, said, neither)) + " |")
o2a, lw = tally(K["or_to_and"]), tally(K["line_wrong"])

# Table 3: first run, original checker
for kind, label in [("line_left_out", "A line number left out of a joining line"), ("line_wrong", "A wrong earlier line number"),
                    ("term_repeated", "A term written twice (harmless)"), ("spelling_word", "Two letters swapped in a text word"),
                    ("spelling_heading", "Two letters swapped in a subject heading"), ("and_to_or", "AND changed to OR"),
                    ("or_to_and", "OR changed to AND"), ("explode_dropped", "Explosion dropped"),
                    ("truncation_dropped", "Truncation dropped"), ("title_only", "Narrowed to title only"),
                    ("term_left_out", "One alternative left out of an OR")]:
    g = [r for r in first["rows"] if r["kind"] == kind]
    c(f"| {label} | {len(g)} | {sum(r['static'] == 'warned' for r in g)} |")
s_warn = sum(r["static"] == "warned" for r in first["rows"])
c(f"| **All kinds** | **{planted}** | **{s_warn}** |")
c(f"{planted} mistakes were planted and {s_warn} ({pc(s_warn / planted, 1)}) drew a new warning")
ll, lw1, tr_ = ([sum(r["static"] == "warned" for r in first["rows"] if r["kind"] == k), sum(r["kind"] == k for r in first["rows"])]
                for k in ("line_left_out", "line_wrong", "term_repeated"))
c(f"All of a line left out ({ll[0]} of {ll[1]}), a wrong line number ({lw1[0]} of {lw1[1]}) and a repeated term ({tr_[0]} of {tr_[1]})")
u = sum(first["warnings_on_unchanged"].values())
c(f"already drew {u} warnings")
c(f"into the {first['strategies']} strategies")
c(f"In the {first['strategies']} translatable strategies")
c(f"mistakes planted in the {first['strategies']} translatable strategies")

# abstract, results, discussion
c(f"Of {planted} planted mistakes, {harm} lost at least one included study. The tool warned of {w1} of these before searching, "
  f"{o2a[3]} through checks added after first results were seen; {neither} gave no warning and no unrecognised term.")
c(f"The {harm} harmful mistakes came from {len({r['id'] for r in rows if r['lost']})} strategies and are not independent.")
must(w1 - w0 == o2a[3] and o2a[2] == 0, "extra warnings are all OR-to-AND")
c(f"Of the {planted} planted mistakes, all were searched and {harm} ({pc(harm / planted, 1)}) were harmful.")
c(f"warned of {w1} of the {harm} before searching. PubMed named an unfound term for {said} more, and {neither} showed neither sign (Table 4).")
c(f"would have warned of only {w0}, all line-number mistakes, leaving {harm - w0 - said} with neither sign.")
must(w0 == tally(K["line_wrong"])[2] + tally(K["line_left_out"])[2], "original warnings are line mistakes")
c(f"({o2a[1]} of the {harm}) and of harm with no sign ({o2a[5]} of the {neither}). The {w1} warnings are not a held-back result: {o2a[3]} are for OR typed as AND")


def ratio(group):
    return [r["records"] / r["base_records"] for r in group]


a, b = ratio(K["and_to_or"]), ratio(K["line_wrong"])
c(f"AND changed to OR returned a median of {statistics.median(a):.0f} times as many records as the unchanged translation, "
  f"and more than twice as many in {sum(x > 2 for x in a)} of {len(a)} cases. A wrong line number returned more than twice as many in "
  f"{sum(x > 2 for x in b)} of {len(b)}.")
silent = [r for r in rows if r["lost"] and r["static"] != "warned" and not r["unrecognised"]]


def seen(k):
    return statistics.mean(1 - math.comb(r["n"] - r["lost"], min(k, r["n"])) / math.comb(r["n"], min(k, r["n"])) for r in silent)


c(f"For the {len(silent)} harmful mistakes with neither sign, a searcher holding 5 of the found studies, chosen at random (or all of them where fewer than 5 were found), would on average "
  f"have had a {pc(seen(5))} chance of seeing one go missing, and with 10 (or all) a {pc(seen(10))} chance.")
must(all(r["n"] > 0 for r in silent), "min(k, n) in seen()")
sw, sh = K["spelling_word"], K["spelling_heading"]
c(f"PubMed named an unfound term for {sum(bool(r['unrecognised']) for r in sw)} of all {len(sw)} misspelt words and all {len(sh)} misspelt headings")
must(all(r["unrecognised"] for r in sh), "all headings named")
rec("The later checker also drew 17 warnings on the 63 unchanged strategies", "docs/seeded-results.md", r"gives 17 warnings across the 63")
rec("against 14 for the original checker", "docs/seeded-results.md", r"gives 17 warnings across the 63")
c(f"The unchanged strategies drew {u} warnings from this checker. The later checker used for Table 4 drew 17 on the same 63 (see below), so the two counts differ by {17 - u}; the saved files do not itemise the {17 - u}.")
must(17 - u == 3, "17 minus 14 is 3")
rec("(commit b3a3ee2)", "docs/seeded-results.md", r"gives 17 warnings across the 63")
must("warn when a line number would be searched as a word" in git("log", "-1", "--format=%s", "b3a3ee2").stdout, "b3a3ee2 subject")
RERUN = PAPER / "test_rerun_22dec.txt"
rec("the Python tests were run at the current head of the repository (commit 946d980) and gave 1,130 passed and 2 skipped", RERUN, r"commit 946d980", r"1130 passed, 2 skipped")
must(git("rev-parse", "--short", "946d980").stdout.strip() == "946d980", "946d980 exists")
must(all(1 < tally(K[k])[1] <= 3 for k in K if k not in ("or_to_and", "line_wrong", "and_to_or", "term_repeated")), "2 or 3 harmful cases")
c("Several kinds had only 2 or 3 harmful cases.")
c(f"With checks added afterwards it warned of {w1} of {harm} harmful mistakes, and {neither} showed no warning and no unfound term.")
c(f"{o2a[5]} harmful OR-to-AND mistakes showed no sign")
c(f"Unfound term named for {sum(bool(r['unrecognised']) for r in sw)} of {len(sw)} misspelt words")

# post hoc AND/OR checks and the range rule
j = load("reports/joins-test.json")
x, y = j["planted"]["or_to_and"], j["planted"]["and_to_or"]
xl, xh = cp(x["warned"], x["planted"])
yl, yh = cp(y["warned"], y["planted"])
fa = len(j["unchanged"]["and_of_alternatives"]) + len(j["unchanged"]["ends_in_or"])
c(f"tested once on {j['strategies']} strategies not used to design them. They flagged {x['warned']} of {x['planted']} changes of OR to AND "
  f"({pc(x['warned'] / x['planted'])}; exact 95% interval {pc(xl)} to {pc(xh)}) and {y['warned']} of {y['planted']} changes of AND to OR "
  f"({pc(y['warned'] / y['planted'])}; {pc(yl)} to {pc(yh)}), with warnings on unchanged strategies in {fa} of {j['strategies']}")
c(f"tested them on the {j['strategies']} other translatable strategies")
c(f"The denominators ({x['planted']} and {y['planted']}) are the strategies among the {j['strategies']}")
rec("warned on at most three unchanged strategies", "docs/joins-protocol.md", r"at most 3 of the unchanged")
g = load("reports/range-and-test.json")
harmful_only = sum(any(r["lost"] for r in K["or_to_and"] if r["id"] == i) for i in g["caught_only_by_this_rule"])
must(g["warns_on_unchanged"] == [] and g["code_commit"] == "f323807", "range rule file")
c(f"tested on {g['strategies']} strategies not used to design it")
c(f"warned of {len(g['caught_only_by_this_rule'])} of {g['planted']} planted OR-to-AND mistakes that no earlier rule had flagged, {harmful_only} of which were harmful")

# heading suggestions
s = load("reports/suggest-measure.json")
used = [r for r in s["rows"] if not r.get("no_harmful_removal")]
ex = [r for r in used if r["exploded"]]
ot = [r for r in used if not r["exploded"]]
back = lambda grp: sum(r["place"] is not None for r in grp)
lo, hi = cp(back(used), len(used))
med = statistics.median(r["shown"] for r in used)
must(s["code_commit"] == "48dab96" and len(s["rows"]) == first["strategies"], "suggestion file")
c(f"Of the {len(s['rows'])} strategies, {len(used)} had a heading whose removal lost an included study. Its name was suggested in "
  f"{back(used)} of the {len(used)} ({pc(back(used) / len(used))}; exact 95% interval {pc(lo)} to {pc(hi)}): {back(ex)} of {len(ex)} exploded "
  f"headings and {back(ot)} of {len(ot)} others. A median of {med:.0f} headings was shown")
c(f"weakly measured ({len(used)} removed headings)")
c(f"removed heading suggested in {back(used)} of {len(used)} cases")
rec("One of the 63 strategies failed with a rate limit", "docs/suggest-results.md", r"CD012019\) failed with HTTP 429")

# ---------------------------------------------------------------- numbers held only in written records
sb = load("reports/scoreboard.json")
tr = sb["totals"]["arms"]["translation"]
rec("On 35 development topics with 787 included studies in PubMed, the translator at commit 1ede176 translated 32 and refused 3",
    "docs/scoreboard.md", r"35 Cochrane review topics \(CLEF TAR 2019\), 787", r"Code: 1ede176", r"\| 32 \| 762 \|")
must(sb["code_commit"] == "1ede176" and sb["totals"]["topics"] == 35 and tr["searched"] == 32, "scoreboard file")
rec("The median number of records was 1,868, against 739", "docs/scoreboard.md", r"\b739\b", r"1,868")
in_translated = sum(t["included"] for t in sb["topics"] if t["arms"]["translation"]["status"] == "run")
in_refused = sb["totals"]["included"] - in_translated
c(f"(which held {in_refused} included studies)")
c(f"retrieved {tr['found']} of {sb['totals']['included']} ({pc(tr['share'], 1)}), or {tr['found']} of {in_translated} among translated topics")
rec("seven of the eight untranslated strategies used a stem of fewer than four letters", "docs/heldout-results.md", r"Seven topics failed on this")
must(T1["n"] - T1["tr"] == 8, "eight refused in test 1")
rec("Without the two topics seen beforehand, 8 of 16 were translated", "docs/heldout-results.md", r"only 16 were unseen", r"8 of 16")
rec("only 14% of original records were retrieved", "docs/heldout-results.md", r"0\.137|14%")
rec("two of its 18 topics were later found", "docs/heldout-results.md", r"two of the 18 topics had been displayed")
rec("median share at least 0.99, at least 9 in 10 translated topics at 0.90 or above, and at least 4 in 5 topics translated",
    "docs/dta-protocol.md", r"0\.99", r"0\.90")
rec("from no topic below 0.90 to 9 in 10", "docs/dta-protocol.md", r"0\.90")
rec("retrieved at least 99% of the original records still in PubMed and returned at most twice as many; that at least 34 of 39 topics (by the same rule, 29 of 33) had to pass",
    "docs/scoring-contract.md", r"At least 99% of the original records", r"34 \|")
must(need(39) == 34 and T3["need"] == 29, "34 of 39, 29 of 33")
rec("until 63 of 70 strategies already seen passed", "docs/scoring-contract.md", r"63 of the 70")
rec("with only 40 of 70 seen strategies passing", "docs/scoring-contract.md", r"40 of 70")
rec("40 of 70 seen strategies passing against 63 required", "docs/scoring-contract.md", r"40 of 70")
rec("the contract's floor", "docs/scoring-contract.md", r"0\.70")
rec("lower bound exceeds 0.70", "docs/scoring-contract.md", r"0\.70")
rec("one-sided 97.5% lower bound", "docs/scoring-contract.md", r"one-sided 97\.5%")
rec("no translated topic retrieved under 99%", "reports/fidelity-dta-sealed.json", r'"share"')
rec("(8 topics in test 2, 6 in test 3)", "docs/dta-sealed-results.md", r"39 sealed topics; 6 left out")
must(T2["n"] + 8 == 40 and T3["n"] + 6 == 39, "PubMed-syntax counts")
rec("at most one mistake of each of 11 kinds", "docs/seeded-protocol.md", r"2026-12-08", r"term_repeated")
must(len(K) == 11, "eleven kinds")
rec("that a searcher holding 5 or 10 of the found studies", "docs/seeded-protocol.md", r"k = 5, 10 and all n")
rec("30 are marked as not searched exactly as written", "docs/known-faults.md", r"30 of 63 translatable")
rec("Of 63 translatable benchmark strategies", "docs/known-faults.md", r"30 of 63 translatable")
rec("terms for 45 sources", "data/sources.json", r'"id"')
must(len(load("data/sources.json")["sources"]) == 45, "45 sources")
rec("CLEF TAR 2019, Task 2 [13] (https://github.com/CLEF-TAR/tar, commit dbc13d02, MIT licence)", "data/benchmark/clef2019-dta-heldout.json", r"dbc13d02")

# software checks and live examples: recorded in this folder's CHECKS.md, not re-run here
CH = PAPER / "CHECKS.md"
rec("(commit 48dab96: 1,086 passed, 2 skipped)", CH, r"1,086 passed, 2 skipped")
rec("the JavaScript port agreed with recorded outputs of the Python code in all cases", CH, r"2,725 translation cases and 65 inputs", r"270/270", r"3,800 cases")
size = int(git("cat-file", "-s", "48dab96:app/synthesis-search.html").stdout)
c(f"(about {size / 1000:.0f} kB)")
rec("returned 58 records and all 6 known studies", CH, r"58 records, 6 of 6")
rec("returned 117,414 records and 9 of 11 known studies", CH, r"117,414 records, 9 of 11")
rec("58 records to screen, 6 of 6 known studies found with a 95% interval of 54% to 100%", CH, r"58 records, 6 of 6")
must(f"{cp(6, 6)[0]:.2f}" == "0.54", "interval for 6 of 6")
rec("2001 trial", CH, r"CD012347")
rec("2014 trial", CH, r"CD012347")
rec("(PMIDs 11352373 and 25322078)", CH, r"CD012347")

for phrase, pats in [("in one prospective study of 58 reviews, 16% of included references", (r"58 reviews, 16%",)),
                     ("Among 63 MEDLINE strategies from Cochrane reviews, 90.5% had at least one error and 82.5% had an error", (r"63 strategies assessed, 90\.5%", r"82\.5%")),
                     ("In 137 reviews with reproducible MEDLINE or PubMed strategies, 92.7%", (r"137 reviews, 92\.7%",))]:
    rec(phrase, CH, *pats)

# ---------------------------------------------------------------- added after the referee report
M = [test("remeasure-intervention-heldout.json", "clef2019-intervention-heldout.json", 0),
     test("remeasure-dta-heldout.json", "clef2019-dta-heldout.json", 8),
     test("remeasure-dta-sealed.json", "clef2019-dta-sealed.json", 6)]
must(all(load("reports/" + f)["run"]["code_commit"] == "1ede176" for f in
         ("remeasure-intervention-heldout.json", "remeasure-dta-heldout.json", "remeasure-dta-sealed.json")), "re-measurement commit")
c("On 5 December the same topics, by then seen, were measured again at commit 1ede176 (not a test): "
  f"{M[0]['tr']} of {M[0]['n']}, {M[1]['tr']} of {M[1]['n']} and {M[2]['tr']} of {M[2]['n']} strategies translated, and "
  f"{M[0]['p3']} of {M[0]['n']}, {M[1]['p3']} of {M[1]['n']} and {M[2]['p3']} of {M[2]['n']} met all three contract topic conditions, "
  f"still short of {M[0]['need']}, {M[1]['need']} and {M[2]['need']}.")
c("Included studies found in translated topics were " + f"{M[0]['found']} of {M[0]['inpm']}, {M[1]['found']} of {M[1]['inpm']} and {M[2]['found']} of {M[2]['inpm']}.")
rec("5 of 18, 4 of 32 and 3 of 33 strategies use such a heading", "docs/known-faults.md",
    r"DTA held-out 4 of 32, DTA sealed 3 of 33, intervention dev 2 of 20, intervention held-out 5 of 18")
rec("A second test 1 topic retrieved 88%", "docs/heldout-results.md", r"CD000996 \| 0\.883")
same = {}
for t in load("data/benchmark/clef2019-dta-heldout.json")["topics"]:
    same.setdefault(re.sub(r"\s+", "", "".join(map(str, t["query_lines"]))).lower(), []).append(t["id"])
must([v for v in same.values() if len(v) > 1] == [["CD011975", "CD011984"]], "identical strategies in test 2")

# ---------------------------------------------------------------- added after the panel review
rec("in one evaluation median sensitivity was 85% and the interviewed librarians judged that the queries could not be used without scrutiny [12]",
    CH, r"PMID 39323560.*median sensitivity of 85%", r"to be used without scrutiny")
trailers = set(re.findall(r"(?im)^co-authored-by: (claude[^<]*?) <", git("log", "48dab96", "--format=%B").stdout))
must(trailers == {"Claude Sonnet 5.5"}, f"AI models named in commit records: {trailers}")
c("Commit records name Claude Sonnet 5.5 [OWNER TO CONFIRM all models and versions used].")
must(git("grep", "-iqE", r"anthropic|openai|language model|claude", "48dab96", "--", "allsearch", "js", "app").returncode == 1, "no AI call in the tool")
c("No AI system is used by the tool itself when it runs.")
import json as _j
_pw = _j.loads(git("show", "1609671:reports/published-words.json").stdout)["reviews"]
_doc = git("show", "1609671:docs/published-results.md").stdout
c("Of seven reviews with a usable strategy, one strategy was refused")
must("7 reviews were used. The tool refused one" in _doc, "published look: seven used, one refused")
c("the translations retrieved 377 of 396 PubMed records cited as reports of included studies")
_rows = [[int(x) for x in m] for m in __import__("re").findall(r"^\| PMC\d+ \|[^|]+\| \d+ \| (\d+) \| (\d+) \|", _doc, __import__("re").M)]
must(len(_rows) == 6 and sum(r[0] for r in _rows) == 396 and sum(r[1] for r in _rows) == 377, "published look: 377 of 396")
c("The public repository had moved to commit 1609671 by 12 December 2026")
must(git("merge-base", "--is-ancestor", "1609671", "origin/main").returncode == 0, "1609671 is on the public branch")
must(len(re.findall(r"\S+", TEXT.split("## Abstract")[1].split("## Introduction")[0])) <= 350, "abstract at most 350 words")

# ---------------------------------------------------------------- git: commits and dates
log = git("log", "--all", "--format=%h %ad", "--date=format:%e %B %Y").stdout
days = {" ".join(line.split()[1:]) for line in log.splitlines()}
docs = " ".join(p.read_text(encoding="utf-8", errors="replace") for p in (REPO / "docs").glob("*.md")) + " " + (PAPER / "test_rerun_22dec.txt").read_text(encoding="utf-8")
for m in re.finditer(r"(?<![\w-])(?=[0-9a-f]*\d)(?=[0-9a-f]*[a-f])[0-9a-f]{7}(?![\w-])", TEXT):
    N["git"] += 1
    if git("cat-file", "-e", m.group() + "^{commit}").returncode:
        BAD.append(f"commit not in clone: {m.group()}")
    MASK[m.start():m.end()] = [True] * 7
MONTHS = {"November": 11, "December": 12}
for m in re.finditer(r"\b(\d{1,2}) (Nov(?:ember)?|Dec(?:ember)?)\b(?: 2026)?", TEXT):
    N["git"] += 1
    month = "November" if m[2].startswith("Nov") else "December"
    long, iso = f"{int(m[1])} {month} 2026", f"2026-{MONTHS[month]}-{int(m[1]):02d}"
    if long not in days and long not in docs and iso not in docs:
        BAD.append(f"date not in git log or docs: {m.group()}")
    MASK[m.start():m.end()] = [True] * len(m.group())
must(git("merge-base", "--is-ancestor", "ceca6fa", "6578a02").returncode == 0, "protocol before first result")
must(git("merge-base", "--is-ancestor", "ceca6fa", "0114fd0").returncode == 0, "protocol before searched result")
must(git("diff", "--quiet", "ceca6fa", "50c8806", "--", "docs/seeded-protocol.md", "scripts/seeded.py").returncode == 0, "protocol and script unchanged")
must(git("diff", "--quiet", "c867de1", "50c8806", "--", "docs/suggest-protocol.md", "scripts/suggest_measure.py").returncode == 0, "suggestion protocol unchanged")
must("four minutes later" in TEXT and int(git("log", "-1", "--format=%ct", "6578a02").stdout) - int(git("log", "-1", "--format=%ct", "ceca6fa").stdout) < 270, "four minutes")

# ---------------------------------------------------------------- everything else must be structural
STRUCTURAL = [
    r"\*\*ORCID:\*\*.*", r"\]\(figures/[^)]*\)", r"\[\d+(?:, ?\d+)*\]", r"\b(?:Table|Figure)s? A?\d(?: (?:and|to) \d)?",
    r"\bAppendix \d", r"\b[Tt]ests? [123](?:(?:, | and | or )[123])*", r"\b[Pp]arts? [123]", r"\b95%", r"\bPRESS(?: \w+)? 2015", r"\b2015 elements",
    r"CLEF TAR 2019", r"github\.com/mahmood726-cyber", r"\bCD0\d{5}\b", r"\bversion 0\.1\.0|\*\*Version described:\*\* 0\.1\.0|0\.1\.0", r"Python 3\.1[13](?: or later)?",
    r"\b3\.13\b", r"Version 3\.\d+", r"E-utilities \([^)]*\)", r"\b(?:in )?2001\b", r"up to 10,000( records)?", r"10,000 records",
    r"the 2021 volume", r"\[OWNER TO CONFIRM[^\]]*\]",
]
for pat in STRUCTURAL:
    for m in re.finditer(pat, TEXT):
        MASK[m.start():m.end()] = [True] * len(m.group())
for m in re.finditer(r"\d[\d,.]*", TEXT):
    if not all(MASK[m.start():m.start() + len(m.group().rstrip(".,"))]):
        BAD.append(f"uncovered number {m.group()!r}: ...{TEXT[max(0, m.start() - 70):m.end() + 30]!r}")

print(f"claims {N['claim']}; written records {N['record']}; commit and date checks {N['git']}")
for line in BAD:
    print("MISMATCH", line)
print(f"{len(BAD)} mismatches")
sys.exit(1 if BAD else 0)
