# Testing beyond the benchmarks

2026-11-29. These checks use the strategies already seen. They look for crashes and silent
changes; they say nothing about how well a search finds studies.

## Damage from copying (`tests/test_paste_damage.py`)

Each saved strategy that translates (62) was damaged in ways copying does. The rule: the
same search, a refusal, or a warning that part is unused.

| Damage | Before the fixes | Now |
|---|---|---|
| Invisible characters inside words (zero-width space, soft hyphen) | Changed all 62 silently | Same search |
| Bullets before lines | Changed 55 | Same search |
| Long dash in a line range | Changed 26 | Same search |
| A page number between lines | Changed 18 | Refused |
| A long line wrapped onto two | Changed 22 | Refused, or warned |
| A page footer after the last line | Changed 4 | Refused |
| Doubled or non-breaking spaces | Changed 15 | Same search |

A few remaining differences are letter case, which PubMed ignores. Ovid result counts at
the ends of lines are refused with that reason, not removed.

## Random corruption

About 22,000 randomly corrupted strategies gave no crash, no strategy slower than 0.1
seconds and no query with unbalanced brackets or quotes or a dangling operator.

## Accepted by PubMed

92 translated queries (the saved strategies and a sample of corrupted ones) were sent to
PubMed: no errors and no unknown field tags. PubMed did report some terms as not found,
which the results page lists.

## What this does not show

Only damage that was thought of has been tried. No searcher outside the project has used
the page, and nothing here compares results with Ovid.
