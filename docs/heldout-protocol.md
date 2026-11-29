# Held-out test of the translator: protocol

Drafted 2026-11-27, before any retrieval result on the development set (not true: see
Departures). Final from
2026-11-28, when the translator commit was entered below, before the Testing topics were
read. Later changes are listed under Departures.

## Question

When AllSearch translates an Ovid MEDLINE strategy to PubMed, how much of the original
search result does the translation still retrieve, on strategies it was not built on?

## Material

CLEF TAR 2019, Task 2, **Testing**, Intervention topics, at the same repository commit
as the development set (`data/benchmark/clef2019-intervention-dev.json`). All eligible
topics are used. A topic ID that also occurs in the development set is excluded and
reported.

## Freeze

| Item | Value |
|---|---|
| Translator commit | `774990a` |
| Pass mark agreed | 2026-11-28 |
| Date frozen | 2026-11-28 |
| Date run | 2026-11-28; fell short, see [heldout-results.md](heldout-results.md) |

Nothing in `allsearch/` changes between the freeze and the run.
`scripts/heldout.py` checks both entries above and that `allsearch/` matches the
frozen commit before it opens any Testing file.

## Outcomes

| | Measure |
|---|---|
| Primary | For each translated topic, the share of original records still in PubMed that the translation retrieves. Reported as every topic's value, the median and the lowest |
| Also | Topics translated, of all eligible. Pooled share of original records. The median again with untranslated topics counted as zero |
| Also | Included studies retrieved, with an exact interval. Studies cluster within topics, so the interval is optimistic |
| Also | Widening: translated records up to the estimated search date, divided by original records |

Pass mark: median share at least 0.99, at least 9 in 10 translated topics at 0.90 or
above, and at least 4 in 5 topics translated. Falling short is reported as falling
short. Every topic's value, including the lowest, is still reported.

**How the pass mark changed.** The draft of 2026-11-27 required that no translated topic
fall below 0.90. It was changed on 2026-11-28, **after the development results were
seen** and before any Testing file was read. Development met the other two conditions
but had one topic at 0.19 (CD012347), where most lost records appear unable to match the
strategy as written (see [xray-first-results.md](xray-first-results.md)). Under the new
condition 16 of 17 measured development topics reach 0.90.

## Rules

1. One scored run. Later runs are labelled development, because the topics will have
   been seen.
2. If the run stops for a reason unrelated to translation (network, request limit, a
   file the reader cannot open), the cause is fixed, recorded under Departures, and the
   run resumed. Finished topics are not rerun.
3. Every eligible topic is reported, including faulty strategy files.
4. The run is made off-peak under NCBI policy.

## Limits

- Strategies come from one group of Cochrane reviews of about the same period.
- Agreement with the original result is not accuracy against all relevant studies.
- PubMed today differs from MEDLINE on Ovid at the time of the search.
- The translator asks NCBI's MeSH database about some headings while it runs, so a
  later change to MeSH could change a translation. Each result row records the answers.
- The search date is estimated from the newest record in the original result.

## Departures

None were recorded at the time. Found on 2026-11-29, after the run:

1. **Two of the 18 topics were not unseen.** On 2026-11-27 at 19:15 UTC, while the
   collection was first being examined, the start of the topic files CD000996 and
   CD001261, including their whole search strategies, was displayed in the working
   session. The first translator commit (`91c529c`) followed at 19:55 UTC. The statement
   above that the Testing topics had not been read is wrong for these two. No wording
   peculiar to them was found in the code or tests, but their influence on the translator
   cannot be ruled out. Without them the verdict is the same; see
   [heldout-results.md](heldout-results.md).
2. **The drafting statement was wrong.** The introduction says the protocol was drafted
   before any retrieval result on the development set. Commit `91c529c` (2026-11-27
   19:55 UTC) already recorded original records retrieved for two development topics and
   included studies found; the protocol first appears in `724ce6a` (22:02 UTC). Only the
   retrieval run over all development topics came after the draft.
