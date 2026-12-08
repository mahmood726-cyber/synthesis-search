# Two checks for AND and OR mistakes: protocol, fixed before the test run (2026-12-08)

The [planted-error test](seeded-protocol.md) found that a swapped AND or OR drew no warning (0 of 114, of
`or_to_and` and `and_to_or`). Two checks are added. Both only warn; neither changes what is searched.

## Rules
1. **AND of alternatives:** a line joins 3 or more lines with AND, and at least two thirds of them are single terms
   (one word or phrase, one heading, or one adjacency).
2. **Ends in OR:** the line that produces the final result (looking through limits) joins with OR two or more lines
   that are themselves combinations of lines.

## Design and test material
Both rules were designed after looking at the line structure of the 20 development intervention strategies only. The
other translatable strategies (former intervention and DTA held-out sets) were not looked at for this, although the
translator was tuned on them and the planted-error counts over all 63 had been seen.

## Test, run once
On the other strategies: warnings from each rule on the unchanged strategy, and detection of the planted
`or_to_and` and `and_to_or` mistakes (same planting as the planted-error test).

**Pass mark for keeping a rule:** it warns on at most 3 of the unchanged strategies. Detection is reported as
measured, with no mark. A rule over the mark is removed, not adjusted and re-run.

## Result (2026-12-08, code 03a28fa, `reports/joins-test.json`)
46 strategies not used for design.

| Rule | Warnings on unchanged strategies | Planted mistakes warned |
|---|---|---|
| AND of alternatives | 0 | `or_to_and`: 23 of 42 |
| Ends in OR | 1 | `and_to_or`: 14 of 43 |

Both are within the mark and kept. The one warning (CD012069) is a false alarm: its authors join two whole searches,
efficacy and adverse events, with OR. Planted mistakes are not a sample of real ones.

## Known blind spots
An AND for OR between only two lines, or within a line, and an OR for AND anywhere but the last join.
