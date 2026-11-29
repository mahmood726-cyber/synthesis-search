# Second held-out test of the translator: protocol

Drafted 2026-11-29. The pass mark and rules were agreed and the translator frozen the
same day, before the run. A check of the saved working sessions on this computer found no
diagnostic-accuracy topic file displayed. Later changes are listed under Departures.

## Question

When AllSearch translates an Ovid MEDLINE strategy to PubMed, how much of the original
search result does the translation still retrieve, on strategies it was not built on?

## Material

CLEF TAR 2019, Task 2, **diagnostic test accuracy (DTA)** topics, Testing and Training
folders together, at the same repository commit as the development set. By file names
there are 8 Testing and 72 Training topic files with 79 different topic IDs; an ID in
both folders is counted once, from Testing. `scripts/heldout_dta.py` applies these steps
in order:

1. A topic ID that occurs in either Intervention folder is left out (by name, none does).
2. The remaining IDs are ordered by a fixed hash of the ID. The first half (rounded up,
   40 topics) is **scored**. The second half (39) is **sealed**: it is not opened, and is
   kept for a later test.
3. A scored-half topic whose contents have been shown in a saved working session
   (`scripts/exposure.py`) is left out.
4. A file that cannot be read as a topic is listed as unreadable.
5. A strategy that is not Ovid is left out: it uses PubMed field tags, or has no Ovid
   heading, field, adjacency or line-range mark. The rule is `not_ovid` in the script and
   does not use the translator.

Every topic left out is listed with the step that removed it.

## Freeze

| Item | Value |
|---|---|
| Translator commit | `265b2b4` |
| Pass mark agreed | 2026-11-29 |
| Date run | 2026-11-29; fell short, see [dta-results.md](dta-results.md) |

Nothing in `allsearch/` changes between the freeze and the run. The script checks this,
and refuses to score a second time once a run has finished.

## Outcomes

| | Measure |
|---|---|
| Primary | For each translated topic, the share of original records still in PubMed that the translation retrieves. Reported as every topic's value, the median and the lowest |
| Also | Topics translated, of all eligible. Pooled share of original records. The median again with untranslated topics counted as zero |
| Also | Included studies retrieved, with an exact interval. Studies cluster within topics, so the interval is optimistic |
| Also | Widening: translated records up to the estimated search date, divided by original records |

Pass mark, **the same three conditions as the first test**: median share at least
0.99, at least 9 in 10 translated topics at 0.90 or above, and at least 4 in 5 eligible
topics translated. A translation marked "may lose records" counts as translated. Falling
short is reported as falling short.

## Rules

1. One scored run. Later runs are labelled development, because the topics will have
   been seen.
2. If the run stops for a reason unrelated to translation (network, request limit, a
   file the reader cannot open), the cause is fixed, recorded under Departures, and the
   run resumed. Finished topics are not rerun.
3. Between this draft and the end of the run, no DTA topic file is opened or displayed
   by hand.
4. The run is made off-peak under NCBI policy.

## Limits

- The translator was built on intervention-review strategies. DTA strategies are written
  differently, so this also tests a kind of search it has not been developed on.
- Strategies come from one organisation's reviews of about the same period.
- Agreement with the original result is not accuracy against all relevant studies.
- The Ovid rule is a simple pattern. It may leave out an Ovid strategy, or let through a
  strategy written for another interface; the translator's refusal then counts.
- The exposure check recognises particular ways a file is displayed, in sessions still
  saved on this computer. It cannot show that nobody has seen a topic. The collection is
  public.
- The relevance file of each folder covers all its topics, sealed ones included. It holds
  PubMed IDs, not strategies.
- PubMed today differs from MEDLINE on Ovid at the time of the search.
- The translator asks NCBI's MeSH database about some headings while it runs, so a later
  change to MeSH could change a translation. Each result row records the answers.
- The search date is estimated from the newest record in the original result.

## Departures

None.
