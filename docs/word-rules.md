# Ovid's word rules applied on this computer

2026-11-30, development. `allsearch/refine.py`, measured by `scripts/refine_measure.py`.
**Not yet part of the search page or the export**, and measured on four strategies only.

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

A word is also read without its apostrophe or hyphen, and a Greek letter also by name.

## Measured

| Strategy | Records before and after | Times the original | Original records removed |
|---|---|---|---|
| CD010526 | 1,612 to 682 | 2.47 to 1.05 | 0 |
| CD012120 | 1,869 to 175 | 11.06 to 1.04 | 0 |
| CD007867 | 2,339 to 1,016 | 2.48 to 1.08 | 0 |
| CD006715 | 805 to 805 | 5.40 to 5.40 | 0 |

The first three move from failing to passing both limits. CD006715 searches "all fields"
(`.af.`), which is not judged here, and also fails because PubMed's search had already
lost records; the rules cannot recover those.

## How much to trust this

- Four strategies, chosen as small ones that return too much. Seen strategies, used for
  development.
- The first run removed one original record (CD007867): "group's" did not match
  `groups`. The word reading was changed after seeing it, so 0 removed is not a test.
- A removed record is a lost record. The rules can only be trusted after they have been
  run on every seen strategy, and then on unseen ones.
- PubMed lists at most 10,000 records for one search, so larger results are not covered.
- It needs every candidate record downloaded: about one request per 200 records.
- The agreed scoring rules speak of the translated search. Counting results after these
  rules changes what is scored, and needs the owner's agreement before any test.
