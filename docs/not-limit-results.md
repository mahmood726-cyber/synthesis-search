# "X not (X limited to …)" and "not any date": results

[Protocol](not-limit-protocol.md), fixed before the code and the run. Run on 12 December 2026. Data:
`reports/not-limit.json`. 1,120 tests pass, 2 skipped.

## PMC10233616 (diabetes care)
| | Before | After |
|---|---|---|
| Line 56, `54 not 55` | 25,332 | **662** |
| PubMed's own count of line 54 without English records | | 662 |
| Records for the whole search | 26,566 | 7,794 |
| Listed studies found, of 548 | 294 | 195 |

The mark is met. The 99 studies no longer found had reached the result through the fault: English-language records
outside the search's date line. The review is an update, and most of its 548 included studies are older than the dates
this strategy searches, so 195 is not a recall figure.

## PMC10463554 (epilepsy in pregnancy)
The `(1$ or 2$).ed.` line is now read, but the search is **still refused**: `line 124: more truncated words than PubMed
can search`. That limit was behind the two earlier refusals.

## Where the four refused published searches stand
Two now run. Two are refused for the same reason, too many truncated words (PMC10463554, PMC9631864).
