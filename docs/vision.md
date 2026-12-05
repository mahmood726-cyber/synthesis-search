# A search you can test

Draft, 2026-11-27. This is the direction of the project; [plan.md](plan.md) covers
sources and phases.

## What is wrong with searching now

A reviewer writes a long Boolean strategy, runs it, and screens whatever comes back.

- **No feedback.** Nothing says whether a line works, or what was missed.
- **Faults go unnoticed.** One study of 137 reviews reported errors in 92.7% of search
  strategies, most affecting recall
  ([Salvador-Oliván 2019](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC6466507/)).
- **Cost is invisible.** Nobody sees which line adds thousands of records to screen.
- **Each database is a separate hand translation.**
- **The output is a pile of citations**, not the studies behind them.

A single box over more databases would keep all of these.

## The change

Treat a search as an instrument that has to pass tests before anyone relies on it.

| | The search should | Status |
|---|---|---|
| 1 Test | Run against studies already known to be relevant | Built, PubMed |
| 2 Explain | Say which condition excluded each missed study, and how that study is indexed | Built, PubMed |
| 3 Check | Flag broken lines, repeats and terms the database does not recognise | Built, PubMed |
| 4 Price | Show what each part adds to the screening pile and what only it finds | Built, PubMed |
| 5 Repair | Propose changes, each with its measured gain and cost; the person decides | Not built (shown once by hand) |
| 6 Translate | Write one strategy for every source without silently losing records | PubMed only |
| 7 Look elsewhere | Search by independent routes (citations, meaning, registries) and show what each alone finds | Registry and Europe PMC compared; citations and meaning not built |
| 8 Account | Give a receipt: every source, exact query, date, and what was not searched | A JSON receipt of the PubMed query and build, ClinicalTrials.gov terms and data time, and the WHO file's fingerprint; not signed, so not proof ([review](review-2026-12-01.md)) |
| 9 Report studies | One card per study, including trials with no linked publication | Trials grouped with linked papers; accuracy not measured |
| 10 Stay current | Rerun and say what is new | Not built |

## Rules that keep it honest

- Finding all known studies is **not** proof of completeness. Report it as a test passed.
- Tuning a search on known studies can overfit it. Hold some back and test on those
  once.
- A term that finds no known study may still be the only route to an unknown one.
- Estimates of what is still missing are diagnostics. A recent citation-search tool
  reported its capture-recapture estimate running low
  ([SnowBallSLR](https://www.researchgate.net/publication/415632379_SnowBallSLR_saturation-aware_and_reproducible_citation_searching_for_systematic_reviews),
  seen as a search summary).
- AI may propose terms. Only a measured run decides whether they help.

## What already exists

Most of these ideas have precedents, among them searchrefiner, QueryVis, CiteSource,
searchbuildR, PubMed Search Tester, Medline Transpose, Polyglot, citationchaser and
Symmathy. The [research review](research/search-and-screening-2026-11.md) compares them
from their descriptions; we have tested none. We do not claim to be first or only. The
aim is one tool that does all of it, openly, with its own error rates published.

## How we would show it changes practice

1. **Audit.** Run the X-ray on a random sample of published strategies, protocol fixed
   in advance: how often are there broken lines, unrecognised terms, or included studies
   the strategy cannot retrieve?
2. **Translator accuracy.** Score on unseen strategies, once. Done three times: two fell
   short and the third passed; all three sets have since been looked at, so none is unseen now.
3. **Randomised comparison.** Reviewers improve a strategy with or without the tool.
   Outcomes: recall on studies hidden from both groups, records to screen, time.

Until 3 is done, "transforms searching" is a goal, not a finding.
