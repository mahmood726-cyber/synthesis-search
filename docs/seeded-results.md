# Planted errors: results

[Protocol](seeded-protocol.md), fixed before measuring. Searched on PubMed on 12 December 2026, code 48dab96,
1,774 requests, no failed strategy. Data: `reports/seeded-search.json`.

608 mistakes were planted in 63 published strategies, at most one of each kind in each. 79 were **harmful**: the
changed strategy lost at least one of the review's included studies that the unchanged one found.

| Planted mistake | Planted | Harmful | Harmful and warned before searching | Harmful, PubMed named an unfound term | Harmful and neither |
|---|---|---|---|---|---|
| OR changed to AND | 56 | 48 | 32 | 0 | 16 |
| Wrong line number | 56 | 13 | 13 | 0 | 0 |
| Misspelt word | 63 | 3 | 0 | 2 | 1 |
| `exp` removed | 56 | 3 | 0 | 0 | 3 |
| Truncation removed | 62 | 3 | 0 | 0 | 3 |
| Line left out | 57 | 3 | 3 | 0 | 0 |
| Misspelt heading | 53 | 2 | 0 | 2 | 0 |
| Narrowed to title | 37 | 2 | 0 | 0 | 2 |
| Alternative left out | 55 | 2 | 0 | 0 | 2 |
| AND changed to OR | 58 | 0 | 0 | 0 | 0 |
| Alternative written twice | 55 | 0 | 0 | 0 | 0 |
| **All** | **608** | **79** | **48** | **4** | **27** |

- Of 79 harmful mistakes, 48 drew a warning before searching. PubMed named an unfound term for 4 more. 27 showed
  neither.
- **The OR-to-AND figure is flattered.** The warning for it was designed on 20 of these strategies. On the other 46
  it warned on 23 of 42 planted OR-to-AND mistakes, harmful or not ([joins test](joins-protocol.md)).
- PubMed named an unfound term for 42 of 63 misspelt words and 53 of 53 misspelt headings, harmful or not. The page
  shows these after a search. None was warned before searching.
- Known studies: for the 27 with neither sign, a searcher holding 5 of the found studies, chosen at random, would
  on average have a 66% chance of seeing one go missing; with 10, 79%; with 20, 93%.
- On the unchanged strategies the same code gives 17 warnings across the 63. They are possible false alarms; none was
  judged.

## Limits
Planted mistakes are not a sample of the mistakes searchers make, so no overall share of mistakes caught is claimed.
Only losses of included studies count as harm, so a mistake that floods the results (AND changed to OR) shows none.
Several kinds have only 2 or 3 harmful cases. The strategies are development material: the translator was tuned on
many of them.
