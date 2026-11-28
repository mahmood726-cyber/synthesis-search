# Faults and limits

Kept so that nothing found is forgotten. State on 2026-11-28.

## Measured

| What | Result | Where |
|---|---|---|
| Unseen test of the translator (scored once) | Fell short: 10 of 18 topics translated; 8 of 10 at 0.90 or above | [heldout-results.md](heldout-results.md) |
| Included studies found, 35 development topics | 752 of 787; the original searches found all | [scoreboard.md](scoreboard.md) |

## Silent faults found and fixed

Each raised no error and changed results.

| Fault | Seen in |
|---|---|
| Brackets inside a word emptied most of a long OR | CD008201 |
| PubMed's drug-class search left out narrower classes | CD008170 |
| `:` truncation and `.xs.` searched as words | CD006468 |
| Authors' notes in square brackets searched as words: 196 included studies lost | CD012069 |

Four found in one day suggests there are others. A new unseen test is needed.

## Open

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
