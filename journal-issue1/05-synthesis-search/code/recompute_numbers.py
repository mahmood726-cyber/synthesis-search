"""Recompute every number in Tables 2 and 3 of the manuscript from the committed result files of the
Synthesis Search repository. Read-only: nothing is written to the repository and no request is made.

Usage:  python recompute_numbers.py <path to a clone of synthesis-search> > ../recompute_output.txt
"""
import io
import json
import math
import statistics
import sys
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
ROOT = Path(sys.argv[1])
R = ROOT / "reports"
B = ROOT / "data" / "benchmark"

TESTS = [  # label, report, benchmark file, PubMed-syntax topics left out before scoring (from the protocols)
    ("Test 1", "fidelity-heldout.json", "clef2019-intervention-heldout.json", None),
    ("Test 2", "fidelity-dta.json", "clef2019-dta-heldout.json", 8),
    ("Test 3", "fidelity-dta-sealed.json", "clef2019-dta-sealed.json", 6),
]


def cp(k, n, level=0.95):
    """Clopper-Pearson interval (two-sided) by bisection on the binomial tail."""
    def tail(p, a, b):
        if p <= 0 or p >= 1:
            return 1.0 if (p <= 0 and a == 0) else 0.0
        return math.fsum(math.exp(math.lgamma(n + 1) - math.lgamma(i + 1) - math.lgamma(n - i + 1)
                                  + i * math.log(p) + (n - i) * math.log1p(-p)) for i in range(a, b + 1))

    def solve(f, target, inc):
        lo, hi = 1e-12, 1 - 1e-12
        for _ in range(100):
            mid = (lo + hi) / 2
            if (f(mid) < target) == inc:
                lo = mid
            else:
                hi = mid
        return (lo + hi) / 2
    h = (1 - level) / 2
    lo = 0.0 if k == 0 else solve(lambda p: tail(p, k, n), h, True)
    hi = 1.0 if k == n else solve(lambda p: tail(p, 0, k), h, False)
    return lo, hi


def min_pass(n, floor=0.70):
    """Smallest k whose exact one-sided 97.5% lower bound exceeds the floor (= two-sided 95% lower limit)."""
    for k in range(n + 1):
        if cp(k, n)[0] > floor:
            return k
    return None


for label, rep, bench, left_out in TESTS:
    d = json.loads((R / rep).read_text(encoding="utf-8"))
    topics = d["topics"]
    listed = {t["id"]: len(t["included"]) for t in json.loads((B / bench).read_text(encoding="utf-8"))["topics"]}
    ran = [t for t in topics if t["status"] == "run"]
    refused = [t for t in topics if t["status"] != "run"]
    shares = [t["share"] for t in ran]
    wid = [t["widening"] for t in ran if t.get("widening") is not None]
    inc_found = sum(t["included_found"] for t in ran)
    inc_pm = sum(t["included"] for t in ran)
    inc_refused_listed = sum(listed[t["id"]] for t in refused)
    inc_ran_listed = sum(listed[t["id"]] for t in ran)
    p12 = sum(t["share"] >= 0.99 for t in ran)
    p123 = sum(t["share"] >= 0.99 and t["widening"] is not None and t["widening"] <= 2.0 for t in ran)
    n = len(topics)
    print(f"== {label} ({rep}; benchmark {bench}; run at {d.get('run', {}).get('at', 'n/a')}, code {d.get('run', {}).get('code_commit', 'n/a')})")
    print(f"topics {n}; translated {len(ran)}; refused {len(refused)}")
    print(f"median share {statistics.median(shares):.4f}; lowest {min(shares):.4f}; pooled (reported) {d['totals']['pooled_share']:.4f}")
    print(f"translated topics at >=0.90: {sum(s >= 0.90 for s in shares)} of {len(ran)}; at >=0.99: {p12}")
    print(f"median widening {statistics.median(wid):.2f}; largest {max(wid):.1f}; topics with widening > 2: {sum(w > 2 for w in wid)}")
    print(f"included studies in PubMed, translated topics: {inc_found} of {inc_pm}")
    print(f"listed included studies (benchmark file): translated topics {inc_ran_listed}; refused topics {inc_refused_listed}")
    print(f"refusals counted as missed: {inc_found} of {inc_pm + inc_refused_listed} (uses listed counts for refused topics; "
          f"the listed count may include studies no longer in PubMed)")
    lo, hi = cp(p123, n)
    print(f"contract topic conditions all met: {p123} of {n}; exact 95% CI {lo:.2f} to {hi:.2f}; needed {min_pass(n)} of {n}")
    if left_out:
        print(f"  with {left_out} PubMed-syntax topics as failures: {p123} of {n + left_out}; needed {min_pass(n + left_out)}")
    print(f"  translated topics under 99%: {[ (t['id'], round(t['share'], 3)) for t in ran if t['share'] < 0.99]}")
    print(f"  widening > 2: {[ (t['id'], round(t['widening'], 1)) for t in ran if t.get('widening') and t['widening'] > 2]}")
    print(f"  refused reasons: {[ (t['id'], t.get('reason', '')[:60]) for t in refused]}")
    print()

print("== Planted mistakes, part 1 (reports/seeded-static.json)")
s = json.loads((R / "seeded-static.json").read_text(encoding="utf-8"))
kinds = {}
for r in s["rows"]:
    k = kinds.setdefault(r["kind"], [0, 0])
    k[0] += 1
    k[1] += r["static"] == "warned"
for k, (p, w) in sorted(kinds.items()):
    print(f"{k}: planted {p}, warned {w}")
print(f"total planted {len(s['rows'])}, warned {sum(v[1] for v in kinds.values())}, strategies {s['strategies']}")
print("warnings on unchanged strategies:", s["warnings_on_unchanged"], "sum =", sum(s["warnings_on_unchanged"].values()))
print()
print("== Post hoc AND/OR checks (reports/joins-test.json)")
j = json.loads((R / "joins-test.json").read_text(encoding="utf-8"))
print(json.dumps(j, indent=1))
print("or_to_and planted in whole 63:", kinds["or_to_and"][0], "; and_to_or:", kinds["and_to_or"][0])

print()
print("== Exact 95% intervals used in the text")
for lab, k, n in [("or_to_and warned (post hoc check)", 23, 42), ("and_to_or warned (post hoc check)", 14, 43),
                  ("false warnings on unchanged strategies (post hoc checks, 1 strategy)", 1, 46),
                  ("part 1: all kinds warned", 168, 608), ("line_left_out warned", 57, 57)]:
    lo, hi = cp(k, n)
    print(f"{lab}: {k} of {n}: {lo:.3f} to {hi:.3f}")
