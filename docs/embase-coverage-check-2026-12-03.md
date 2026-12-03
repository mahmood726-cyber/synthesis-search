# Is an Embase randomised trial also in PubMed? A coverage check, 3 December 2026

Question (from the owner): could AllSearch stand in for MEDLINE plus Embase for most
reviews, if the question is only randomised trials from the last ten years and the target is
95% of the journal papers (not conference abstracts)?

This note measures one part of that: **coverage**, meaning whether the paper is in PubMed at
all. It does not measure whether a search finds it. Searching was measured separately
(scoreboard: 762 of 787 on topics where every study was in MEDLINE).

## Method

Ovid Embase 1974 to 1 December 2026 (the owner's subscription), 3 December 2026.

1. Records tagged with the Emtree heading "randomized controlled trial", publication type
   "article", published 2016 to 2024: 276,358. Of these, 136,210 have "randomised" or
   "randomized" in the title (the stricter set used for the sample).
2. Nine clinical areas, each a title-word filter on that set (cardiology, oncology, mental
   health, diabetes and obesity, surgery and anaesthesia, children and pregnancy, infection,
   neurology and pain, exercise and rehabilitation). First 50 records of each area as Ovid
   listed them: 450 records. **Not a random sample.**
3. Each title looked up in PubMed (title words searched, then candidate titles compared by
   word overlap, match at 0.7 or more). This was done from the Ovid page with NCBI's public
   service. About 110 requests were made in the working day, over the NCBI 100-request
   guidance for peak hours (the scoreboard's own rule); spaced, no errors.

## Result

| Area | In PubMed of 50 |
| --- | --- |
| Mental health | 49 |
| Infection | 49 |
| Diabetes and obesity | 48 |
| Children and pregnancy | 45 |
| Cardiology | 44 |
| Oncology | 43 |
| Surgery and anaesthesia | 41 |
| Neurology and pain | 41 |
| Exercise and rehabilitation | 39 |
| **All** | **399 of 450 (88.7%)** |

The 51 not found:

- **16 look like conference abstracts** that Embase types as "article" (journal supplements:
  Alzheimer's and Dementia 18(S8), Critical Care Medicine supplement, Journal of Hypertension
  supplement pages, Journal of Urology abstract numbers). The owner's target excludes these.
  Sorted by a text rule on the source line, not by reading each one.
- **35 are journal articles** mostly from journals that appear not to be in PubMed (small
  regional or society journals: Indian, Iranian, Turkish, Russian, Brazilian and similar).
  A journal-name check found no PubMed records 2016 to 2025 for most, but that check
  matches the NLM journal title exactly and can fail on a name difference. A few (Journal of
  Pediatric Intensive Care, Acta Anaesthesiologica Belgica, Journal of Digestive Endoscopy)
  are in PubMed, so some of these may be matching misses rather than true absences.

Excluding the 16 abstracts: 399 of 434 journal papers, **91.9%** found. If all 35 were true
absences that is the figure; if some are matching misses it is a little higher. It is
**below the 95% target, by roughly two to five points on this sample.**

## What this does and does not show

- The gap is concentrated in rehabilitation, surgery and anaesthesia, and neurology; cardiology,
  mental health, infection and diabetes are at or near 95% and above.
- The missing papers are mostly in small regional journals. Whether a Cochrane-type review
  would include them is not measured here (an attempt to collect included-study lists from
  Cochrane was stopped when the site started returning a bot-check page).
- Embase's trial tag is broad; the title filter makes it stricter but still not a hand
  check of each paper.
- This is coverage only. Search recall (does the strategy find a paper that is there) comes on
  top, and registers could recover some trials not in PubMed (not measured here).
- Sample: 450 records, first page of each area, not random. Treat the percentages as
  indications, not estimates with an interval.

## To close the gap

1. Re-run with a random start in each area and a hand check of every miss.
2. Check the 35 in Embase and PubMed by title or DOI to separate true absences from matching
   errors.
3. See whether the trial registers (already searched by AllSearch) hold records for the
   missing trials: many regional-journal trials are registered in CTRI (India) or IRCT (Iran).
