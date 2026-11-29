# Faults and limits

Kept so that nothing found is forgotten. State on 2026-11-29.

## Measured

| What | Result | Where |
|---|---|---|
| Unseen test of the translator (scored once) | Fell short: 10 of 18 topics translated; 8 of 10 at 0.90 or above | [heldout-results.md](heldout-results.md) |
| Second unseen test, diagnostic-accuracy strategies (scored once) | Fell short: 24 of 32 topics translated; 23 of 24 at 0.90 or above | [dta-results.md](dta-results.md) |
| Included studies found, 35 development topics | 752 of 787; the original searches found all | [scoreboard.md](scoreboard.md) |

## Silent faults found and fixed

Each raised no error and changed results.

| Fault | Seen in |
|---|---|
| Brackets inside a word emptied most of a long OR | CD008201 |
| PubMed's drug-class search left out narrower classes | CD008170 |
| `:` truncation and `.xs.` searched as words | CD006468 |
| Authors' notes in square brackets searched as words: 196 included studies lost | CD012069 |
| `remove duplicates from` searched as words: all original records lost | CD009044 |

Four found in one day suggested there were others, and the second unseen test found one.
There may be more.

## Open

- A short stem inside a phrase (`brain dea*`) is dropped, which can widen a search
  hundreds of times; it is noted, but nothing limits it (CD009694). Another translation
  returns 11 times the original number of records (CD010173).
- Refused in the second test's strategies after the fixes: `du.fs.`, `V?Q`, `CT*`,
  `.ti. ab .`, and one strategy file with a stray bracket.
- The second test's pass mark has not been met on unseen strategies. 39 topics are sealed
  for a retest.
- Four development strategies are refused (see the scoreboard).
- Three-letter stems are searched as three forms only and may lose records.
- Study links between PubMed and ClinicalTrials.gov: accuracy not measured.
- Coverage only ([coverage.md](coverage.md), [checks](coverage-checks.md)): in health
  reviews Europe PMC added 0.3% beyond PubMed and 6.2% were in neither. Of the 131 studies in neither,
  at least 40 are conference abstracts ([checks](coverage-checks.md)). What registries,
  regional databases and Crossref searching add is not measured.
- No other search tool has been tested. Europe PMC was compared only on title words.
- WHO ICTRP, regional databases and OpenAlex are not searched: access or reuse terms
  are unresolved (see [source-register.md](source-register.md)).
