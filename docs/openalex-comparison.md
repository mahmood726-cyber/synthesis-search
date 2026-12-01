# OpenAlex comparison on 20 seen strategies: unfinished

2026-11-30, under [the protocol](openalex-protocol.md). **No conclusion yet: 2 of the 20
were run on OpenAlex, and the decision rule cannot be applied.**

## Why it stopped

The automated browser run of the remaining strategies was refused by the permission check
of the assistant's own software, as unauthorised access. It was not attempted another
way. Related facts, read the same day:

- OpenAlex's [robots file](https://openalex.org/robots.txt) disallows search pages
  (`/q?`) to general crawlers, allows them to some user-directed AI agents, and says to
  use the API or the snapshot.
- Its terms (revised 2 October 2026) forbid a disproportionately large load, and copying
  data for an unauthorised purpose without written consent. No rule naming automated
  browsing was found.
- The first look and the two strategies below were also run by script in a browser, about
  two dozen page loads in all.

## AllSearch, all 20

`reports/openalex-allsearch.json`; 18 requests on PubMed for the two measured again.
**12 of 20 pass** the [scoring rules](scoring-contract.md): 3 refused, 5 translated
strategies fail on lost records or breadth. These strategies were used to develop
AllSearch.

| Topic | Records retrieved | Times as many returned | Result |
|---|---|---|---|
| CD012521 | refused | | fail |
| CD011053 | 99.87% | 1.14 | pass |
| CD010753 | 99.96% | 1.90 | pass |
| CD009044 | refused | | fail |
| CD010705 | 100% | 1.16 | pass |
| CD011140 | 99.65% | 1.17 | pass |
| CD012223 | 100% | 1.07 | pass |
| CD005253 | 100% | 1.05 | pass |
| CD011975 | 99.96% | 1.41 | pass |
| CD010355 | 100% | 1.21 | pass |
| CD009647 | 100% | 2.84 | fail |
| CD008782 | refused | | fail |
| CD006468 | 97.96% | 1.04 | fail |
| CD010864 | 99.88% | 1.27 | pass |
| CD011977 | 98.46% | 2.11 | fail |
| CD008201 | 99.13% | 2.07 | fail |
| CD012233 | 100% | 1.04 | pass |
| CD010019 | 90.93% | 2.06 | fail |
| CD008892 | 100% | 1.48 | pass |
| CD012019 | 99.98% | 1.08 | pass |

## OpenAlex, 2 of 20

| Topic | What happened | Result |
|---|---|---|
| CD012521 | Not translated: "OR has nothing before it" | fail |
| CD011053 | Translated; returned 57 of the 100 sampled records. Records held and returned in all were not completed | fail on retrieval |

## To finish

Route changed on 1 December ([protocol](openalex-protocol.md)): the website translates, by
hand; the API counts. Tools are written and tested; **no sample strategy has been run by
this route yet**.

1. `python scripts/openalex_sample.py` then `python scripts/openalex_form.py`
2. Open `data/raw/openalex/paste.html`, work through the 20, save the results file
3. `python scripts/openalex_run.py <the saved file>` (writes `reports/openalex-api.json`)
