"""The one test run of docs/range-and-protocol.md. Offline."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT)]

import seeded  # noqa: E402
from allsearch import lint  # noqa: E402


def lines(raw, new):
    return {f["line"] for f in lint.lint(raw) if (lint.AND_RANGE in f["message"]) == new
            and (new or f["message"] in [j["message"] for j in lint.joins(lint.lint(raw))])}


others = [item for name, item in seeded.topics() if "intervention-dev" not in name]
alarms, planted, new_catches = [], 0, []
for item in others:
    raw = item["query_lines"]
    if lines(raw, True):
        alarms.append(item["id"])
    change = seeded.plant(item["id"], raw, "or_to_and")
    if change:
        planted += 1
        changed = change[0]
        if lines(changed, True) - lines(raw, True) and not lines(changed, False) - lines(raw, False):
            new_catches.append(item["id"])
result = {"protocol": "docs/range-and-protocol.md", "code_commit": seeded.commit(),
          "strategies": len(others), "warns_on_unchanged": alarms, "planted": planted,
          "caught_only_by_this_rule": new_catches}
seeded.write(ROOT / "reports" / "range-and-test.json", result)
print(json.dumps(result, indent=1))
