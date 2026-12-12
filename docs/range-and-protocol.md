# Warning on AND over a range of lines: protocol, fixed before the test run (2026-12-12)

The [planted-error test](seeded-results.md) left OR typed as AND as the largest source of silent loss. In the 17
translatable development intervention strategies, one harmful case drew no warning: `or/` typed as `and/` over six
lines (CD008201).

## Rule
A line that reads `and/N-M` with three or more lines in the range is warned. It only warns; nothing searched changes.

## Design material
The 17 development strategies only. There the existing AND rule caught 13 of 14 planted OR-to-AND mistakes; this rule
caught 9, including the one the other missed, and warned on no unchanged strategy. A wider rule (counting a line of
ORed terms as one idea) caught all 14 but warned on 3 unchanged strategies, and was dropped.

## Test, run once
On the other 46 translatable strategies, whose AND lines were not looked at for this rule (the translator was tuned on
them and pooled planted-error counts were seen): warnings on the unchanged strategies, and planted OR-to-AND mistakes
warned by this rule that the existing rules miss.

**Pass mark:** it warns on at most 3 unchanged strategies. A rule over the mark is removed, not adjusted and re-run.
The count of catches is partly built in, because planting turns any `or/N-M` line into `and/N-M`; the false-alarm
count is the informative one.

## Result (2026-12-12, code f323807, `reports/range-and-test.json`)
46 strategies not used for design: warnings on unchanged strategies **0** (mark: at most 3, so the rule is kept). Of 42
planted OR-to-AND mistakes, 3 were warned by this rule and by no earlier one.
Of those 3, 2 lost an included study in the planted-error test.

After the run the message wording was softened (it had claimed such a range is "usually" meant as `or/`, which was
not measured). What is flagged did not change.
