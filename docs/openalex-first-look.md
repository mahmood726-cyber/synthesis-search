# OpenAlex website: a first look on one strategy

2026-11-30, in a browser, not signed in, nothing paid. **One strategy, already seen, and
chosen in AllSearch's favour**: the shortest development strategy on which AllSearch
passes the [stricter score](scoring-contract-draft.md). It shows how a comparison can be
made. It does not show which tool is better.

Topic CD010778 (intralesional treatment against wide resection for chondrosarcoma),
18 numbered Ovid lines, pasted whole into the search box on openalex.org.

## What the website did

It translated the strategy and listed five differences: exploded headings searched as
words in title, abstract and keywords; unexploded headings likewise; `.mp.` narrowed to
those three; the entry-date limit left out; line 18 run with the lines it combines.

Query as shown:

```
title-abstract-keywords has ((chondrosarcoma OR chondrosarcoma* OR chondroma OR
enchondroma* OR chondroma*) AND (intra-lesion* OR intralesion* OR curettage OR phenol*
OR ethanol OR "bone cement" OR cryotherapy) AND (surgery OR amputation OR resect* OR
amputat*))
```

## Numbers

Counted on the website by adding `and pmid is (...)` to the query, 100 identifiers at a
time. AllSearch's figures are the saved measurement of 28 November
(`reports/fidelity-dev-narrow-phrases.json`, translator `26745ab`).

| | OpenAlex | AllSearch on PubMed |
|---|---|---|
| Original records held by the source | 337 of 339 | 339 of 339 |
| Original records retrieved | **197 of 339** (51, 61, 62, 23) | 339 of 339 |
| Review's included studies retrieved | 15 of 18 (all 18 are held) | 18 of 18 |
| Records returned | 664 to date; 417 with year to 2017 | 420 with entry date to 2018-02-14 |

The two record counts use different date limits and are only roughly comparable.

## What this does not show

- One strategy from 70, picked where AllSearch does well. No general conclusion follows.
- The original results come from MEDLINE, so a tool searching PubMed is favoured by
  construction. OpenAlex also holds records PubMed does not (35 conference abstracts
  appeared in its unrestricted result); whether any is an eligible study was not checked.
- OpenAlex searched title, abstract and keywords. Some of its loss may come from that
  choice rather than from headings; the two were not separated.

## Access and cost, as seen

- Searching, the translation and the query editor worked without an account.
- Exporting results asks for a log-in.
- The [pricing page](https://openalex.org/pricing) offers paid API budgets and
  subscriptions, and says every account gets US$1 of API use a day free. OpenAlex is
  therefore part free, part paid. It is used here only for comparison.

## Next

Repeat on all 70 seen strategies, or a sample fixed in advance, before drawing any
conclusion. By hand this is about ten page loads for a strategy like this one and more
for larger result sets.
