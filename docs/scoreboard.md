# Scoreboard

Run 2026-11-28 14:00 UTC. Made by `scripts/scoreboard.py`; numbers in `reports/scoreboard.json`.

35 Cochrane review topics (CLEF TAR 2019), 787 included studies in PubMed.

| Way of searching | Searched | Included studies found | Share (95% interval) | Topics with all found | Median records |
|---|---|---|---|---|---|
| Original Ovid search (reference, by construction) | 35 | 787 | 1.000 | 35 | 739 |
| Review strategy, translated by AllSearch (PubMed) | 31 | 752 | 0.956 (0.939 to 0.969) | 30 | 2,120 |
| Review title words (PubMed) | 35 | 98 | 0.125 (0.102 to 0.150) | 1 | 19 |
| Review title words (Europe PMC) | 35 | 91 | 0.116 (0.094 to 0.140) | 0 | 1,240 |

## Where AllSearch loses

Topics where it found fewer included studies than the original search did.

| Topic | AllSearch | Best title search | Included | Reason, if refused |
|---|---|---|---|---|
| CD007868 | 0 | 0 | 3 | line 27: limits line 27, which is not an earlier line |
| CD012347 | 9 | 8 | 11 |  |
| CD012521 | 0 | 0 | 1 | line 1: unexpected 'EXP' |
| CD012930 | 0 | 8 | 19 | line 18: range 11-77 refers to lines that are not earlier lines |
| CD010558 | 0 | 4 | 10 | line 12: field label not understood: 'double-blind*.ti,ab,kf,hw.' |

## What this cannot show

- Every included study lies in the original MEDLINE result, so nothing here shows what registries, Europe PMC or other sources add.
- The title searches are naive. They compare two engines on the same words; an expert searching either would do better.
- The translator was corrected using these topics. These are development figures, not an unseen test.
- Record counts include records added since the original searches.
- Intervals treat studies as independent; they cluster within topics.
- No other search tool has been tested.
