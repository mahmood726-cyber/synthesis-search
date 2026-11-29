# Narrowing translations that return far too much: experiment

2026-11-29. **Development only**: every strategy here had already been seen, and the
translator was not changed. Script: `scripts/breadth.py`. Numbers:
`reports/breadth-experiment.json`.

## What causes the breadth

When PubMed cannot express a phrase, the translator joins its words with AND. A word whose
stem is too short for a wildcard is then left out, so `brain dea*` becomes `brain`.
Adjacency widened to AND is the other large cause, and none of these changes addresses it.

## Changes tried

| Name | Change |
|---|---|
| short | Search a phrase exactly, as PubMed's quoted phrase, if it holds a three-letter stem |
| wild | The same for any phrase with a wildcard |
| all | The same for any phrase searched in all fields |
| humans | Translate `limit to humans` as `"humans"[mh]` |

In a separate probe, PubMed's quoted wildcard phrase (`"brain dea*"`) missed none of the
exact phrases it was compared with, for five phrases. That is a small check, not proof.

## Result on the original result sets

"Newly lost" counts original records the current translation retrieves and the changed one
does not. Breadth is records returned up to the original date, divided by the original
count; the medians are over the strategies each change touched.

| Change | Strategies touched | Records newly lost | Over 5 times, before and after | Median breadth, before and after |
|---|---|---|---|---|
| short | 5 | 1 (in 1) | 3, 1 | 14.82, 1.20 |
| wild | 32 | 3 (in 2) | 5, 3 | 1.41, 1.27 |
| all | 40 | 3 (in 2) | 6, 3 | 1.41, 1.34 |
| humans | 2 | 0 | 1, 1 | not meaningful for 2 |

No included study was lost by any change. Largest effects:

| Strategy | Now | short | wild |
|---|---|---|---|
| CD009694 | 376.6 | 1.89 | 1.25 |
| CD012551 | 14.8 | 1.13 | 1.04 |
| CD012120 | 11.1 | not touched | 9.09 |
| CD012347 | 105.2 | 105.12 | 104.18 |
| CD010173 | 11.4 | not touched | 11.38 |

## Reading

`short` gives most of the benefit while changing the fewest strategies. It breaks the rule
that a translation should not lose records, so it would have to be marked "may lose
records". PubMed reported some quoted phrases as not found in these runs; such a phrase
returns nothing, and how often that would drop records on other strategies is not known.
The changes were not tried in combination. Nothing was adopted in this experiment.

**Adopted later the same day** (`26745ab`), after the silent faults in the
[review](review-2026-11-29.md) were fixed: `short` only. Measured again on the seen
strategies (`reports/fidelity-*-narrow-phrases.json`): CD009694 376.6 to 1.89, CD012551
14.8 to 1.13, one record newly lost (CD008803), no included study lost.
