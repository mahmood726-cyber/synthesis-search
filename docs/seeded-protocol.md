# Planted errors: does the checker notice? Protocol, fixed before measuring (2026-12-08)

AllSearch says it checks a strategy before you rely on it. Nothing has measured whether it notices a mistake.
This is step 3 of the [plan](plan.md).

## Strategies
The 70 strategies of the development intervention set, the former intervention held-out set and the former DTA
held-out set, as far as they translate unchanged. The sealed DTA set is not read. Published strategies may already
hold mistakes of their own; they are treated as the starting point, not as correct.

## Planted errors
At most one planted error of each kind in each strategy, chosen by a fixed hash of topic and kind, only in lines
that feed the final line and are not excluded by NOT. A change that leaves the parsed strategy the same is not used.

| Kind | Change |
|---|---|
| `spelling_word` | two neighbouring letters swapped in a text word of 6 letters or more |
| `spelling_heading` | the same in a subject heading |
| `line_left_out` | one line number removed from a line that joins lines |
| `line_wrong` | one line number replaced by another earlier line number not already there |
| `or_to_and` | a line joining with OR joins with AND |
| `and_to_or` | a line joining with AND joins with OR |
| `explode_dropped` | `exp` removed from a heading |
| `truncation_dropped` | `*` or `$` removed from a word |
| `title_only` | `.ti,ab.` or `.tw.` narrowed to `.ti.` |
| `term_left_out` | one alternative removed from an OR written within a line |
| `term_repeated` | one alternative written twice (harmless; the checker should still say so) |

## What counts as noticed
1. **Without searching:** the changed strategy is refused, or the checker shows a warning the unchanged one did not.
   Translation notes do not count: they describe the translator, not the searcher's mistake.
2. **PubMed says so:** the search of the changed strategy reports a term it cannot find that the unchanged one did not.
3. **A known study goes missing:** among the review's included studies that the unchanged translation finds (n), the
   changed one loses L. If a searcher gave k of them, chosen at random, the chance that at least one is missing is
   1 - C(n-L, k) / C(n, k). Reported for k = 5, 10 and all n.

A planted error is **harmful** here if it loses at least one included study. Records gained or lost in total are also
reported, since an error can harm a search without losing any included study.

## Also reported
Warnings on the unchanged strategies, by message. They are possible false alarms; none is judged here.

## Limits
Planted errors are not a sample of the errors searchers make, so no overall "share of mistakes caught" is claimed:
results are by kind. The included studies were all found by the original search, and a searcher's known studies are
not a random draw from them. Few strategies hold some constructions, so some kinds have small counts. No pass mark
is set: this is a first measurement. Changing the checker after reading these results makes these strategies
development material for that change.
