# Ovid's word rules applied on this computer

2026-11-30, development. `allsearch/refine.py`, measured by `scripts/refine_measure.py`.
**Not yet part of the search page or the export**, and measured on 13 strategies only.

## The problem

PubMed cannot search word stems near one another, so the translator searches
`(blood adj3 clot*)` as `blood AND clot*`, and similar lines the same way. Many seen
strategies fail the [scoring rules](scoring-contract.md) by returning far too much.

## The method

1. Run the translated search on PubMed, up to the date wanted.
2. Download those records (free).
3. Ask PubMed which of them match each condition this computer does not judge: subject
   headings, publication types and the like.
4. Apply Ovid's adjacency, phrase, truncation and field rules to each record's title,
   abstract, original title, keywords, headings and substance names.
5. Remove a record only when the whole strategy cannot be true of it. Anything unknown
   keeps the record. Exclusions are left to PubMed.

A word is also read without its apostrophe, hyphen or inner full stop, and a Greek letter
also by name.

## Measured

13 strategies, 1 December (`reports/refine.json`). Development: all had been seen. Four
were chosen as small ones that return too much; nine more are the smallest others, as
far as a limit of 100 requests reached.

| | Before | After |
|---|---|---|
| Records, all 13 together | 8,433 | 4,072 |
| Strategies within both [scoring limits](scoring-contract.md) | 7 | 10 |
| Original records removed, of 3,213 retrieved | | 0 |

| Strategy | Records before and after | Times the original |
|---|---|---|
| CD010526 | 1,612 to 682 | 2.47 to 1.05 |
| CD012120 | 1,869 to 175 | 11.06 to 1.04 |
| CD007867 | 2,339 to 1,016 | 2.48 to 1.08 |
| CD011977 | 411 to 201 | 2.11 to 1.03 |
| CD009694 | 304 to 178 | 1.89 to 1.11 |
| CD006715 | 805 to 805 | 5.40 to 5.40 |

The other seven changed less. The first three move from failing to passing both limits.
CD011977 is now narrow enough but still fails: PubMed's search had already lost records.
CD006715 searches "all fields" (`.af.`), which is not judged here, and fails for both
reasons. The rules cannot recover lost records.

## How much to trust this

- Mostly small strategies, all seen, used for development.
- **Each of two runs on new material removed an original record**, and the word reading
  was then changed: "group's" did not match `groups` (CD007867), and "C.T.A." did not
  match `CTA` (CD009694, 1 December). So 0 removed is not a test, and other such
  differences between PubMed's or Ovid's word reading and this one should be expected.
- A removed record is a lost record. The rules can only be trusted after they have been
  run on every seen strategy, and then on unseen ones.
- PubMed lists at most 10,000 records for one search, so larger results are not covered.
- It needs every candidate record downloaded: about one request per 200 records.
- The agreed scoring rules speak of the translated search. Counting results after these
  rules changes what is scored, and needs the owner's agreement before any test.
