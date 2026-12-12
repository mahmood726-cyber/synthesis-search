# The word suggestions on published searches: results

[Protocol](published-protocol.md). Run on 12 December 2026. Data: `reports/published-words.json` (every word, its
judgement and what it found). The review texts are not kept in this repository.

## Reviews
Of 22 hits, 15 were protocols or editorials with no included studies. 7 reviews were used. The tool refused one
(PMC9631864, stroke and perception: "more truncated words than PubMed can search"). The other six:

| Review | Topic | Lines | Known studies | Found | Box shown | Words |
|---|---|---|---|---|---|---|
| PMC12178777 | virtual reality after stroke | 25 | 163 | 154 | yes | 16 |
| PMC11812092 | physical rehabilitation after stroke | 53 | 142 | 134 | yes | 29 |
| PMC11285297 | service organisation in atrial fibrillation | 80 | 17 | 16 | yes | 6 |
| PMC10996021 | psychological care in heart disease | 81 | 32 | 31 | yes | 5 |
| PMC11600501 | inotropes, adult cardiac surgery | 51 | 27 | 27 | no, nothing missed | 0 |
| PMC11590178 | inotropes, children's cardiac surgery | 78 | 15 | 15 | no, nothing missed | 0 |

In all, 377 of 396 known studies were found (19 missed). "Found" means the PubMed translation retrieved the record,
with no studies held back, for reviews whose included studies were known to their searchers.

## What the box showed
The box named seven lines. **Three of them were the randomised-trial filter** (`or/43-49` and the like), and 23 of
the 56 words were offered there: `training`, `upper`, `chronic`, `cognitive`, `mild`. Those are topic words. Adding
one to a trial filter lets studies of any design through. This is a fault in the tool, not noise.

## Judged, then measured
- **5 of 56** words named the review's population, intervention or comparator (`exercises`, `conductive`,
  `accidents`, `task`, `webcare`). One judge, an AI, from the word and the title only.
- Added to its line, **53 of 56** found at least one missed study. This says little: each word was taken from a
  missed study's record.
- The price was high. The median word added **3,677 records** to screen. 14 words found a study for 500 extra
  records or fewer, and 2 of those 14 were judged to name a concept.
- Some cheap ones are sound although judged "no" from the title: `cardioverter`, `defibrillator`, `implantable`
  (19 to 42 extra records, a heart population), and `ankles` (9), a plural the strategy had left out.

## Limits
Six reviews, all Cochrane, three topics. Only 19 studies were missed, so the words rest on few records. The strict
judgement counts only what a title states. No searcher has used the box.

## Changed afterwards
A trial filter (a `.pt.` term naming trials under the line) now gets no heading or word suggestions, and the page says
why. Re-run in Chrome on the four reviews with a box: lines 22, 50 and 77 show the note, and the other lines show
what they did before. Other kinds of design filter (cohort headings, for one) are not recognised. These six reviews
are now development material. 1,109 tests pass, 2 skipped.

The word box was removed later the same day ([why](narrow-words-results.md)).
