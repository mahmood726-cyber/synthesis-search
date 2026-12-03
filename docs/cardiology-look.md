# Searches in open-access cardiology reviews: first look

2026-11-29 and 30. Rules: [cardiology-protocol.md](cardiology-protocol.md). A first look
with no pass mark. Numbers: `reports/cardiology-first.json`, `cardiology.json`,
`cardiology-after.json`, `ovid-line-comparison.json`.

## Sample

22 open-access Cochrane reviews (all that matched, less the pilot) and 40 other
meta-analyses that mention an Ovid search (of 448 that matched).

## What the main text prints (second pass)

| | Cochrane (22) | Others (40) |
|---|---|---|
| Points to a supplementary file | 13 | 22 |
| A line-by-line Ovid MEDLINE strategy | 6 | 2 |
| Search lines, database not identified | 1 | 0 |
| A PubMed-syntax query | 2 | 1 |
| No strategy found | 0 | 15 |

Sorted automatically and not checked by hand. "No strategy found" may include strategies
the extractor did not recognise. The first pass missed one MEDLINE strategy through an
extractor fault, corrected before the second.

## Translation

| | Translator `ed5c826`, unchanged | After the fixes (`e885a6c`, development) |
|---|---|---|
| Ovid MEDLINE strategies translated | 5 of 8 | 8 of 8 |

The three refusals came from how strategies are printed: a result count in brackets after
every line (1 article), `/or` with no space (2) and a typeset asterisk `∗` (1 of those 2).
The second column is not a test: the translator was changed after seeing them.

Included studies could be checked in one review only, because the others' article files
carry no PubMed IDs: all 15 of its included records in PubMed were retrieved.

## Supplementary search files of the Cochrane reviews

13 files downloaded with the user's permission; one was the pilot. Rules written before
the download. Numbers: `reports/cardiology-supplements.json` and `-after.json`. These
strategies had not been displayed or downloaded before the first run.

| | First run (translator `e885a6c`) | After the fixes (`4a7b1fb`, development) |
|---|---|---|
| Files | 12 | 12 |
| Ovid MEDLINE strategy found | 10 | 11 |
| Translated | **4 of 10** | 8 of 11 |
| Run on PubMed without error | 4 | 7 |

One file uses PubMed syntax, so finding no Ovid strategy in it was right.

First-run refusals: a line beginning "AND" in a strategy mixing layouts; the fields
`.au.`, `.ti,ab,nm,kf.`, `.ti,ab,nm.` and `.dt.`; and `lip?em*`.

Still refused after the fixes: the mixed layout; `.dt.`, whose PubMed meaning is not
confirmed; and a strategy with a bracket missing from one line as published.

**Open:** one translated strategy (PMC13587224) cannot be run. Spelling out its many `?`
wildcards gives about 24,000 characters with 755 truncated terms, and PubMed returns a
server error. It fails with a message, not silently.

**Fixed later on 2026-11-30** (development): above 250 truncated terms, truncated words
are widened to their stems and each says so. That strategy then ran, returning 9,031
records. No translation of the saved strategies changed. The limit lies between the
largest query seen to run (173 terms) and the smallest seen to fail (309); it is not a
limit PubMed has published.

The two saved benchmark strategies touched by the wildcard change lost nothing: CD008201
retrieved the same 3,543 original records; CD011053, refused before, retrieved 2,232 of
2,235 with all 7 included studies.

## One comparison with Ovid

PMC10806408 (CC BY) prints Ovid's count for each of its 32 lines. PubMed was counted to
30 September 2022; the review states a search in September 2022.

| Measure | Result |
|---|---|
| Median PubMed count divided by Ovid count | 1.17 |
| Lines within 10% | 8 of 32 |
| Lines more than 10% below Ovid | 0 |
| Lines more than twice Ovid | 3 |
| Final line | 718 in Ovid, 1,232 in PubMed (1.72) |

| Line | Ovid | PubMed | Likely reason |
|---|---|---|---|
| `controlled clinical trial.pt.` | 94,229 | 668,631 | PubMed's `[pt]` also took in narrower types, such as randomised trials (since 3 December 2026 `.pt.` is searched as `[pt:noexp]`; this table is from before) |
| `((novel or new) adj5 anticoagulant*).tw.` | 5,210 | 13,529 | Adjacency with a wildcard becomes AND |
| `heart attack*.tw.` | 5,811 | 12,681 | The phrase becomes two words joined by AND |

Counts do not show that the same records were retrieved: no line falling short is not
proof that none was lost. One review is one example.

## The publication-type fault

Searched as that type only, `"controlled clinical trial"[pt:noexp]` counted 94,892
records to 30 September 2022, against Ovid's 94,229 (the present translation: 668,631).

**Not adopted yet.** `scripts/pt_exact.py` checks on the saved strategies whether the
change loses any original record. It changes 29 strategies and needs about 322 PubMed
requests, which NCBI takes only in its quiet hours.

## Not done

- The other 35 supplementary documents were not downloaded.
