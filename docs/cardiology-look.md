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
| `controlled clinical trial.pt.` | 94,229 | 668,631 | PubMed's `[pt]` also takes in narrower types, such as randomised trials |
| `((novel or new) adj5 anticoagulant*).tw.` | 5,210 | 13,529 | Adjacency with a wildcard becomes AND |
| `heart attack*.tw.` | 5,811 | 12,681 | The phrase becomes two words joined by AND |

Counts do not show that the same records were retrieved: no line falling short is not
proof that none was lost. One review is one example.

## Next, not yet done

- Translate `.pt.` as the exact type (`[pt:noexp]`), measured on the saved strategies for
  lost records first.
- Fetch the supplementary files, where most of these searches are.
