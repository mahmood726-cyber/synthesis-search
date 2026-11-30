# A look at searches in open-access cardiology reviews: rules

Written 2026-11-29, before any sampled article was read. A first look, **with no pass
mark**. Translator: commit `ed5c826`, unchanged until the first results are recorded.

## Material

Europe PMC, open-access articles only, first published 2022-01-01 to 2026-11-29, whose
title contains one of: heart failure, coronary, atrial fibrillation, myocardial
infarction, hypertension, cardiovascular, cardiac.

- **Set A, Cochrane:** every such review in *Cochrane Database of Systematic Reviews*.
- **Set B, other meta-analyses:** title contains "meta-analysis", the article mentions
  "Ovid" and "search strategy", not Cochrane. The 40 that come first when ordered by a
  fixed hash of the PMC identifier.
- **Pilot:** PMC11285297, already opened to test access, is used to write the extractor
  and is left out of both sets.

Because set B requires the word "Ovid", it cannot say how cardiology meta-analyses in
general report searches.

## What is recorded

1. What the article's main text prints: a line-by-line Ovid MEDLINE strategy, a
   PubMed-syntax query, or neither (and whether it points to a supplement). Supplement
   files are not fetched.
2. For each Ovid MEDLINE strategy: translated or refused, with the reason.
3. For each translated one: PubMed records returned, and, for Cochrane reviews, how many
   of the included studies' PubMed records it retrieves. Included studies may have been
   found in other databases, so this is not expected to reach all of them.

Extraction is mechanical (`scripts/cardiology.py`) and can be wrong. It may be corrected
after looking, with the translator unchanged; such corrections are listed below.

## Storage

Article text is held in memory only. Extracted strategy lines and PubMed IDs are kept in
`data/raw/`, which git ignores. Saved results hold identifiers and counts.

## Added 2026-11-30: supplementary search files of the Cochrane reviews

Written before any supplementary file was downloaded. The user approved the download.

- **Material:** the search-strategy file of each of the 13 Cochrane reviews in set A whose
  main text points to a supplement, from the PMC open-access datasets.
- **Pilot:** PMC13656298, first by the same fixed hash, is used to write the reader for
  these files and is left out. 12 are measured.
- **Translator:** commit `e885a6c`, unchanged until the first results are recorded.
- **Recorded:** the same as for the main text: whether an Ovid MEDLINE strategy is found,
  translated or refused with the reason, and the PubMed record count. No pass mark.
- Downloaded files are kept in `data/external/`, which git ignores, treated as untrusted
  and only read.

## Corrections to the extractor

1. 2026-11-29, after the first run: a block holding several databases' strategies under
   typed headings gave only its longest one, so a MEDLINE strategy could be missed. Each
   numbered run is now read with the heading above it. First results:
   `reports/cardiology-first.json`.
2. 2026-11-30, after the first run on the supplementary files: a note in square brackets
   between numbered lines ended the run, so one MEDLINE strategy was missed. Such notes
   are now passed over. First results: `reports/cardiology-supplements.json`.
