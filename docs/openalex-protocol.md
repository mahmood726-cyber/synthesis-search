# OpenAlex website comparison on 20 seen strategies: protocol

Where it stands: [results](openalex-comparison.md).

Fixed 2026-11-30, before any of the 20 was run on OpenAlex. The owner agreed to 20 of the
70 seen strategies chosen at random, using the OpenAlex website. A decision aid, not a
test of either tool: AllSearch was developed on these strategies, and the original
results come from MEDLINE, so both facts favour AllSearch.

## Sample

The 70 seen strategies, without CD010778 (already run, chosen by hand), ordered by
SHA-256 of `allsearch-openalex-2026-11-30:<topic ID>`; strategies identical apart from
spacing and capitals count once; the first 20. `scripts/openalex_sample.py` draws it.

## Why only part of each original result

Checking every original record would take about 590 page loads. OpenAlex's terms forbid
a disproportionately large load and it directs automated users to its API. So each
strategy is checked on 100 of its original records (all, if 100 or fewer), the first 100
ordered by SHA-256 of `allsearch-openalex-2026-11-30:<topic ID>:<PubMed ID>`. About five
page loads a strategy, one at a time, not signed in. If the site limits or blocks the
run, it stops and nothing is worked around.

## OpenAlex measures

| Measure | How |
|---|---|
| Translated | The numbered strategy pasted into the search box gives a query that runs |
| Held | Of the 100 sampled records, how many OpenAlex has (`pmid is`) |
| Retrieved | Of the 100, how many the translated query returns |
| Included studies | How many of the review's included studies the query returns |
| Records | Works returned with publication year before the year of the estimated search date. This leaves out the search year and so favours OpenAlex |

## Pass, per strategy

As in [the scoring rules](scoring-contract.md): translated, at least 99% of original
records, at most twice as many.

- Records: the count above is at most twice the original records still in PubMed.
- Share, judged from the sample: **95 or fewer of 100 fails** (a true share of 99% would
  give that about 3 times in 1,000). With every record sampled, the share is exact. Any
  strategy with 96 to 99 of 100 is reported as undecided and counted as a pass for
  OpenAlex.

## AllSearch measures

The saved measurement of 28 November where the present translator gives the identical
query; otherwise measured again on PubMed, within NCBI's limit for daytime jobs. A
refusal is a fail. Share and records as in the saved measurements.

## Decision

If OpenAlex passes on at least as many of the 20 as AllSearch, AllSearch stops competing
on translation and builds on the checking of searches. Otherwise the plan continues
unchanged. Every strategy's figures are reported, whichever way it falls.

## Change of route, 1 December, before any further run

The browser run was refused (see [where it stands](openalex-comparison.md)), and the
owner agreed to the API if OpenAlex's terms allow. What was read that day:

- The documented API runs OpenAlex's own query language and does not offer the
  translation of another database's strategy (help pages `api/oql` and
  `how-to/search-strategies-from-other-databases`).
- The [terms](https://openalex.org/OpenAlex_termsofservice.pdf) (2 October 2026) were
  read in full: no clause on comparing or benchmarking was found. They forbid a
  disproportionately large load and copying data for an unauthorised purpose without
  written consent.

So the route is now:

1. **By hand:** a person pastes each strategy, numbered, into the website's search box
   and copies the query from the OQL tab, or the error shown
   (`scripts/openalex_form.py`). All 20 are done, including the 2 run on 30 November.
2. **By API, without account or key:** `scripts/openalex_run.py` adds the identifier or
   year condition to that query and reads the counts. About 4 to 5 requests a strategy,
   within the US$0.10 a day allowed without a key.

Sample, measures, pass rule and decision rule are unchanged. A pasted query that the API
does not accept is unmeasured, not failed, until it has been copied again.

Check of the route, on the strategy tried first (CD010778, not in the sample), using the
query recorded in [the first look](openalex-first-look.md): the API gave the website's
figures, 337 of 339 held, 197 retrieved, 15 of 18 included studies and 417 records with
year to 2017.

**Later on 1 December:** the owner asked the assistant to do step 1 too, in the owner's
browser. OpenAlex's [robots file](https://openalex.org/robots.txt), read that day, lets
the agent `Claude-User` open any page a person can. The assistant pastes each strategy
with a real clipboard paste and copies the query from the page address, which holds the
query that ran. The earlier refusal came from the assistant's permission check; this run
was not refused by it.
