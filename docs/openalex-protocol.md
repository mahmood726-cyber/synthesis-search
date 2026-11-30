# OpenAlex website comparison on 20 seen strategies: protocol

Unfinished: see [where it stands](openalex-comparison.md).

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
