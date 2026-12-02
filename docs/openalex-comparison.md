# OpenAlex comparison on 20 seen strategies

**19 of 20 measured. Under the protocol's rule OpenAlex passed 1 of the 19 and AllSearch 12 of the same 19** (OpenAlex can reach at most 2 of 20). This is a decision aid, **not a ranking of the two tools**.

How to read it:

- The pass rule (at least 99% of the MEDLINE-derived original records, at most twice as many records) was written by this project. AllSearch was developed on these strategies and searches the database the originals came from, so the rule and the originals both favour it.

- OpenAlex retrieved **every included study in 13 of 17** translated strategies that have included studies; AllSearch did so in 15 of the 15 of those it translated (AllSearch refused to translate the rest, so the two denominators differ: read the numbers together, and note that AllSearch refused 3 of 19 strategies). Included studies lie inside the original results, so this favours neither tool by construction.

- 17 of 18 OpenAlex translations fail on the share of original records alone. OpenAlex says it searches subject headings as words, which is a likely cause; that was not tested.

- The records limit counts every OpenAlex work, with or without a PubMed ID, so it partly measures what each database holds, not the translation.

- OpenAlex's share is estimated from 100 sampled records; AllSearch's is exact. A share of 96 to 99 of 100 is counted as a pass for OpenAlex.

- The 20 are the first by a fixed hash among 70 strategies already seen. The queries were copied from the page address after pasting each strategy; each was checked only for resembling its own strategy.

**Not measured: CD009647.** The browser tool could not verify the site's safety category on its results page (tried three times; a very long page address is a possible cause, not shown). It is not counted as a failure of OpenAlex.

Counts were taken on: 2026-12-01 (not recorded), 2026-12-02. OpenAlex changes daily, so counts from different days are not exactly comparable.

## Measured by the second route

The strategy was pasted into the website's search box by the assistant in the owner's
browser, at the owner's request; counts are from the API (`reports/openalex-api.json`).

| Topic | OpenAlex holds | OpenAlex retrieves | Included found, OpenAlex | Times as many | OpenAlex | Included found, AllSearch | AllSearch (share, breadth) |
|---|---|---|---|---|---|---|---|
| CD012521 | not translated | | | | fail |  | refused |
| CD011053 | 100/100 | 57/100 | 7/7 | 1.97 | fail | 7/7 | 99.87%, 1.14x, pass |
| CD010753 | 98/100 | 63/100 | 20/20 | 2.61 | fail | 20/20 | 99.96%, 1.90x, pass |
| CD009044 | 100/100 | 66/100 | 1/1 | 6.85 | fail |  | refused |
| CD010705 | 100/100 | 99/100 | 18/18 | 1.93 | pass (undecided share) | 18/18 | 100.00%, 1.16x, pass |
| CD011140 | 100/100 | 16/100 | 0/0 | 0.95 | fail | 0/0 | 99.65%, 1.17x, pass |
| CD012223 | 100/100 | 64/100 | 5/5 | 1.81 | fail | 5/5 | 100.00%, 1.07x, pass |
| CD005253 | 99/100 | 39/100 | 3/3 | 1.64 | fail | 3/3 | 100.00%, 1.05x, pass |
| CD011975 | 100/100 | 78/100 | 60/60 | 1.51 | fail | 60/60 | 99.96%, 1.41x, pass |
| CD010355 | 42/43 | 7/43 | 2/6 | 0.95 | fail | 6/6 | 100.00%, 1.21x, pass |
| CD008782 | 100/100 | 63/100 | 34/34 | 13.84 | fail |  | refused |
| CD006468 | 100/100 | 15/100 | 12/12 | 0.44 | fail | 12/12 | 97.96%, 1.04x, fail |
| CD010864 | 98/100 | 63/100 | 3/3 | 2.44 | fail | 3/3 | 99.88%, 1.27x, pass |
| CD011977 | 100/100 | 71/100 | 36/37 | 4.67 | fail | 37/37 | 98.46%, 2.11x, fail |
| CD008201 | 100/100 | 87/100 | 7/8 | 2.97 | fail | 8/8 | 99.13%, 2.07x, fail |
| CD012233 | 100/100 | 94/100 | 9/9 | 2.19 | fail | 9/9 | 100.00%, 1.04x, pass |
| CD010019 | 99/100 | 0/100 | 0/1 | 1.39 | fail | 1/1 | 90.93%, 2.06x, fail |
| CD008892 | 100/100 | 79/100 | 30/30 | 3.32 | fail | 30/30 | 100.00%, 1.48x, pass |
| CD012019 | 100/100 | 82/100 | 1/1 | 4.03 | fail | 1/1 | 99.98%, 1.08x, pass |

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

