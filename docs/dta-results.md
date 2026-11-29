# Second held-out test of the translator: result

Run once on 2026-11-29, off-peak, with translator commit `265b2b4`, under the
[protocol](dta-protocol.md). No interruption and no departures. 356 PubMed requests.
Material: diagnostic test accuracy strategies from CLEF TAR 2019. Numbers:
`reports/fidelity-dta.json`.

## Verdict: fell short

| Pass mark condition | Required | Result | Met |
|---|---|---|---|
| Median share of original records retrieved | at least 0.99 | 0.9998 | Yes |
| Translated topics at 0.90 or above | at least 9 in 10 | 23 of 24 | Yes |
| Topics translated | at least 4 in 5 | 24 of 32 (0.75) | **No** |

Meeting the third condition needed 26 of 32. One translation also retrieved nothing and
gave no refusal (CD009044, below).

## Which topics

40 topics were scored and 39 stay sealed. Of the 40, 8 were left out because they use
PubMed field tags, leaving 32. None had been displayed, was unreadable or was also an
intervention topic. All 8 left out were checked after the run and are written in PubMed
syntax.

## Other outcomes

| Measure | This test | First test, as run |
|---|---|---|
| Topics translated | 24 of 32 | 10 of 18 |
| Median share | 0.9998 | 1.000 |
| Median with untranslated topics as zero | 0.9997 | 0.510 |
| Lowest share | 0.000 | 0.137 |
| Pooled share | 0.971 | 0.841 |
| Median widening | 1.35 | 1.87 |
| Included studies retrieved, translated topics | 528 of 529 | 145 of 146 |

The interval for 528 of 529 is 0.990 to 1.000. Studies cluster within topics, so it is
optimistic, and it says nothing about the 8 untranslated topics. The two tests use
different kinds of review and different translator versions, so the columns do not
measure improvement on the same material.

## Repeated strategies

Noticed in the review of 2026-11-29: CD011975 and CD011984 have identical strategies and
CD012599 differs from them by one line, so the topics are not independent. Counting only
one of the three (a recalculation made after the results were known), 22 of 30 topics
translated, 21 of 22 reached 0.90 and 481 of 482 included studies were found. The verdict
is the same. The sealed topics may hold further repeats.

## By topic

| Topic | Share | Original records lost | Included found | Widening |
|---|---|---|---|---|
| CD008759 | 1.000 | 0 of 932 | 42 of 42 | 1.36 |
| CD008892 | 1.000 | 0 of 1,499 | 30 of 30 | 1.48 |
| CD009551 | 1.000 | 0 of 1,911 | 16 of 16 | 1.06 |
| CD009647 | 1.000 | 0 of 2,784 | 17 of 17 | 2.84 |
| CD009694 | 1.000 | 0 of 161 | 9 of 9 | **376.61** |
| CD010633 | 1.000 | 0 of 1,573 | 3 of 3 | 1.08 |
| CD010705 | 1.000 | 0 of 114 | 18 of 18 | 1.16 |
| CD011134 | 1.000 | 0 of 1,938 | 48 of 48 | 1.33 |
| CD011431 | 1.000 | 0 of 1,182 | 26 of 26 | 1.18 |
| CD012233 | 1.000 | 0 of 472 | 9 of 9 | 1.04 |
| CD011515 | 0.9999 | 1 of 7,244 | 1 of 1 | 1.23 |
| CD012010 | 0.9999 | 1 of 6,830 | 8 of 8 | 1.33 |
| CD012019 | 0.9998 | 2 of 10,317 | 1 of 1 | 1.08 |
| CD009591 | 0.9997 | 2 of 7,990 | 41 of 41 | 1.08 |
| CD012567 | 0.9997 | 2 of 6,735 | 4 of 4 | 1.41 |
| CD010438 | 0.9997 | 1 of 3,241 | 2 of 2 | 1.44 |
| CD011975 | 0.9996 | 3 of 8,186 | 60 of 60 | 1.41 |
| CD011984 | 0.9996 | 3 of 8,180 | 28 of 28 | 1.41 |
| CD012599 | 0.9996 | 3 of 8,048 | 19 of 19 | 1.37 |
| CD010213 | 0.9995 | 7 of 15,198 | 33 of 33 | 1.39 |
| CD010864 | 0.999 | 3 of 2,505 | 3 of 3 | 1.27 |
| CD010680 | 0.998 | 20 of 8,405 | none listed | 2.73 |
| CD008874 | 0.996 | 10 of 2,382 | 110 of 110 | 4.33 |
| CD009044 | **0.000** | 3,169 of 3,169 | 0 of 1 | 0.01 |

Two translations are marked "may lose records" (CD008892, CD012019); both count as
translated, as the protocol says.

| Not translated | Reason |
|---|---|
| CD008782 | Subheading code `du` not known |
| CD008803 | The same (`du`) |
| CD011053 | Subheading codes `ra`, `ri`, `us` not known |
| CD009135 | Field `.rn` not understood |
| CD010173 | Field list `.tw,ot.` not understood |
| CD011126 | Field list `.ti,ab,hw.` not understood |
| CD011686 | Fewer than four letters before a wildcard (`CT*`) |
| CD012768 | Field list written with spaces (`.ti. ab .`) |

## Looked at after scoring

These observations were made after the result was fixed. These 32 topics, and the 8 left
out, can no longer serve as an unseen test.

- **CD009044, a silent total loss.** Line 36 is the Ovid command
  `remove duplicates from 35`. The translator searched it as the words "remove",
  "duplicates" and "35". The strategy returned 42 records, none of them from the original
  3,169. All 20 sampled lost records fail line 36.
- **CD009694, a translation too broad to use.** It kept every original record but
  returned 62,047 against 161. In the phrase `brain dea*`, the three-letter stem `dea*`
  was left out, so the search asked for "brain" alone. The translation carried notes
  saying so. The pass mark has no limit on widening, so this topic counts as a success
  under it; it should not be read as one.

## Fixed afterwards (development, not a new score)

Later on 2026-11-29 the translator was changed (`354ee22`): the Ovid command
`remove duplicates from` now keeps the line it names, other commands are refused, missing
and retired subheadings are read (retired ones searched as PubMed itself rewrites them;
`du` on a heading searches the heading alone), and `.rn.`, `.ot.` and `.hw.` are read.
Measured again on the same 32 topics, reusing rows whose query had not changed (72
requests; `reports/fidelity-dta-after.json`):

| Measure | Scored run | After the fixes |
|---|---|---|
| Topics translated | 24 of 32 | 27 of 32 |
| Median share | 0.9998 | 0.9999 |
| Translated topics at 0.90 or above | 23 of 24 | 27 of 27 |
| Lowest share | 0.000 | 0.996 |
| Included studies retrieved | 528 of 529 | 665 of 665 |

**This is not a pass.** The translator was changed after seeing these strategies. Only
the 39 sealed topics, or other unseen material, can show whether it now meets the mark.

Still refused: `du.fs.`, which has nothing safe to widen to (CD008782); a wildcard in
`V?Q` (CD011053); `CT*` (CD011686); a field list written with spaces (CD012768); and a
strategy file with a stray bracket on line 2 (CD009044), which was hidden while its last
line was misread. CD010173 now translates but returns 11 times the original number of
records. The short-stem widening in CD009694 is unchanged.

## What this shows

23 of 24 translated strategies reproduced at least 90% of the original result; the other
lost all of it without a refusal. Too many strategies are refused (a quarter here), and
the translator can misread a line without saying so.
