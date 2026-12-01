# OpenAlex comparison on 20 seen strategies

**17 of 20 measured (1 December). The decision is already settled:** OpenAlex passed 1 of
the 17, so it can reach at most 4 of 20, below AllSearch's 12. Under
[the protocol](openalex-protocol.md) the plan continues unchanged.

Translated but not yet counted: CD008201, CD012019 (OpenAlex's free daily
allowance without a key ran out).

**Not measured: CD009647.** The browser tool could not verify the site's safety
category on its results page (tried three times; a very long page address is a
possible cause, not shown). It is not counted as a failure of OpenAlex.

This is a decision aid, **not evidence that either tool is better**: AllSearch was developed
on these strategies, and the original results come from MEDLINE. Both favour AllSearch.

## Measured by the second route

The strategy was pasted into the website's search box by the assistant in the owner's
browser, at the owner's request; the query was copied from the page address; counts are
from the API (`reports/openalex-api.json`). On the same 17, AllSearch passes 11.

| Topic | OpenAlex holds | OpenAlex retrieves | Included found | Times as many | OpenAlex | AllSearch (share, breadth) |
|---|---|---|---|---|---|---|
| CD012521 | not translated | | | | fail | refused |
| CD011053 | 100/100 | 57/100 | 7/7 | 1.97 | fail | 99.87%, 1.14x, pass |
| CD010753 | 98/100 | 63/100 | 20/20 | 2.61 | fail | 99.96%, 1.90x, pass |
| CD009044 | 100/100 | 66/100 | 1/1 | 6.85 | fail | refused |
| CD010705 | 100/100 | 99/100 | 18/18 | 1.93 | pass (undecided share) | 100.00%, 1.16x, pass |
| CD011140 | 100/100 | 16/100 | 0/0 | 0.95 | fail | 99.65%, 1.17x, pass |
| CD012223 | 100/100 | 64/100 | 5/5 | 1.81 | fail | 100.00%, 1.07x, pass |
| CD005253 | 99/100 | 39/100 | 3/3 | 1.64 | fail | 100.00%, 1.05x, pass |
| CD011975 | 100/100 | 78/100 | 60/60 | 1.51 | fail | 99.96%, 1.41x, pass |
| CD010355 | 42/43 | 7/43 | 2/6 | 0.95 | fail | 100.00%, 1.21x, pass |
| CD008782 | 100/100 | 63/100 | 34/34 | 13.84 | fail | refused |
| CD006468 | 100/100 | 15/100 | 12/12 | 0.44 | fail | 97.96%, 1.04x, fail |
| CD010864 | 98/100 | 63/100 | 3/3 | 2.44 | fail | 99.88%, 1.27x, pass |
| CD011977 | 100/100 | 71/100 | 36/37 | 4.67 | fail | 98.46%, 2.11x, fail |
| CD012233 | 100/100 | 94/100 | 9/9 | 2.19 | fail | 100.00%, 1.04x, pass |
| CD010019 | 99/100 | 0/100 | 0/1 | 1.39 | fail | 90.93%, 2.06x, fail |
| CD008892 | 100/100 | 79/100 | 30/30 | 3.32 | fail | 100.00%, 1.48x, pass |

"Holds" and "retrieves" are out of the sampled original records. OpenAlex's website lists
the differences in each translation; subject headings are searched there as words in title,
abstract and keywords.

## Why the first route stopped (30 November)

The automated browser run of the remaining strategies was refused by the permission check
of the assistant's own software, as unauthorised access. It was not attempted another
way. Related facts, read the same day:

- OpenAlex's [robots file](https://openalex.org/robots.txt) disallows search pages
  (`/q?`) to general crawlers, allows them to some user-directed AI agents, and says to
  use the API or the snapshot.
- Its terms (revised 2 October 2026) forbid a disproportionately large load, and copying
  data for an unauthorised purpose without written consent. No rule naming automated
  browsing was found.
- The first look and two sample strategies were also run by script in a browser that day,
  about two dozen page loads in all.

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

