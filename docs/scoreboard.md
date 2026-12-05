# Scoreboard

Run 2026-12-05 02:14 UTC. Made by `scripts/scoreboard.py`; numbers in `reports/scoreboard.json`. Code: 1ede176. Topics whose translation had not changed are reused from earlier runs.

These strategies were used to correct the translator. For the tests on unseen ones: two tests fell short ([heldout-results.md](heldout-results.md), [dta-results.md](dta-results.md)) and a third passed ([dta-sealed-results.md](dta-sealed-results.md)). All three sets have since been looked at and can no longer count as unseen.

35 Cochrane review topics (CLEF TAR 2019), 787 included studies in PubMed.

| Way of searching | Searched | Included studies found (of those in the original Ovid result) | Share (95% interval) | Topics with all found | Median records |
|---|---|---|---|---|---|
| Original Ovid search (reference, by construction) | 35 | 787 | 1.000 | 35 | 739 |
| Review strategy, translated by AllSearch (PubMed) | 32 | 762 | 0.968 (0.953 to 0.979) | 31 | 1,868 |
| Review title words (PubMed) | 35 | 98 | 0.125 (0.102 to 0.150) | 1 | 19 |
| Review title words (Europe PMC) | 35 | 91 | 0.116 (0.094 to 0.140) | 0 | 1,248 |

## Where AllSearch loses

Topics where it found fewer included studies than the original search did.

| Topic | AllSearch | Best title search | Included | Reason, if refused |
|---|---|---|---|---|
| CD007868 | 0 | 0 | 3 | line 27: limits line 27, which is not an earlier line |
| CD012347 | 9 | 8 | 11 |  |
| CD012521 | 0 | 0 | 1 | line 27: not searched because line 1 cannot be read: unexpected 'EXP' |
| CD012930 | 0 | 8 | 19 | line 24: not searched because line 18 cannot be read: range 11-77 refers to lines that are not earlier lines |

## What this cannot show

- Every included study lies in the original MEDLINE result, so nothing here shows what registries, Europe PMC or other sources add.
- The title searches are naive. They compare two engines on the same words; an expert searching either would do better.
- The translator was corrected using these topics. These are development figures, not an unseen test.
- Record counts include records added since the original searches.
- Intervals treat studies as independent; they cluster within topics.
- No other search tool has been tested.
