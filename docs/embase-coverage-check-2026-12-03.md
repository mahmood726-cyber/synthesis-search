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

## Second run: random start, matched by DOI, registers checked (same day)

Same nine areas, 50 records each, but starting at a random position in each list (seeded
once; the rehabilitation page started at record 6 because the jump did not take, so that one is
near the top of its list). Each record was opened in Embase to read its DOI and any trial
registry number; PubMed was searched by DOI first, then by title for what was left.

| Area | In PubMed of 50 |
| --- | --- |
| Oncology | 49 |
| Infection | 49 |
| Mental health | 48 |
| Cardiology | 46 |
| Diabetes and obesity | 46 |
| Neurology and pain | 45 |
| Children and pregnancy | 44 |
| Surgery and anaesthesia | 47 |
| Exercise and rehabilitation | 42 |
| **All** | **416 of 450 (92.4%)** |

Of the 34 not found, 2 are conference abstracts (Alzheimer's and Dementia supplement); the other
32 are journal articles from small regional or society journals (for example Journal of
Clinical and Diagnostic Research, Iranian, Egyptian, Indian, Turkish, Latin American journals).
22 of the 34 had a DOI that PubMed does not hold. **Excluding the 2 abstracts: 416 of 448,
92.9%.** The first run gave 91.9% on journal papers. Both are under 95%, by two to three points.
(The random run had far fewer abstracts than the first page of each list, which is why the
journal-paper figure barely moved.)

### Would the registers close the gap?

Registry numbers found in the Embase record of the missing journal papers: Iranian IRCT 6,
Thai TCTR 1, Japanese UMIN 1, ClinicalTrials.gov 1, none for the rest (about 9 of 32, and one
record was not read). So about a quarter of the missing trials are registered somewhere.

AllSearch reaches ClinicalTrials.gov, ISRCTN, the EU register and CTIS live. IRCT, TCTR and
UMIN come only through a WHO ICTRP export that the user supplies. So automatically only the
one ClinicalTrials.gov trial is reachable (about 0.2 points); with an ICTRP export up to about
eight more (about 1.8 points) **if** a register search for the topic also finds them, which
is not measured. Registered does not mean retrieved.

### Does a register search find the registered missing trial? (one trial, live route)

The only missing trial on a live route is NCT03860831 (ketamine and midazolam for procedural
sedation in children). ClinicalTrials.gov API, same day, words a reviewer might use:

| Words searched | Results | NCT03860831 found |
| --- | --- | --- |
| ketamine midazolam sedation children | 44 | yes |
| ketamine midazolam | 337 | not in the first 100 |
| ketamine midazolam procedural sedation children randomized | 9 | no |

So a register entry is found only if the search words happen to match its record; one trial
is too few to say how often. The IRCT, TCTR and UMIN trials were **not** tested: the project
reads WHO ICTRP only from files the user exports, because the portal's robots.txt bars
automation (docs/known-faults.md), and driving it through a browser would be the same thing.
Testing that route needs the owner to export ICTRP results by hand for a set of topics.

### Does Europe PMC close the gap?

No. 26 of the 32 missing journal papers have a DOI (the other 6 have none in Embase). Europe PMC
holds none of the 26 by DOI. The query was checked on a paper known to be there (a NEJM
article: found), so the empty result is real, not a query fault.

### Would dropping ISRCTN, the EU register and CTIS lose published trials?

Two measures, both for randomised trial papers from 2016 to 2024.

**What the papers cite (Embase, strict set of 136,210 papers with "randomised" in the title).**
Papers carrying a number in the Embase trial-number field (a paper can carry several, so the
rows do not add up):

| Number type | Papers | Share |
| --- | --- | --- |
| ClinicalTrials.gov (NCT) | 44,969 | 33.0% |
| WHO-route registers (CTRI, IRCT, ChiCTR, ACTRN, jRCT, UMIN, TCTR, DRKS, NTR, RBR, CRIS) | 19,181 | 14.1% |
| ISRCTN | 4,394 | 3.2% |
| EU register (EudraCT, EUCTR, CTIS) | 2,258 | 1.7% |

**What the missing papers cite (the 448 random-sample journal papers).** 32 were not in
PubMed. By register number: ClinicalTrials.gov 1, IRCT 7, TCTR 1, UMIN 1, **ISRCTN 0, EU
register 0**, none or not shown 22. (The one ISRCTN number belonged to a conference abstract,
which is out of scope.) So among published randomised trial papers, ISRCTN, EudraCT and CTIS
recovered none of the papers PubMed lacks. With 0 of 448, the upper bound at roughly 95%
confidence is about 0.7 points (rule of three); that is a statement about this sample only.

What this does not measure: trials that have no paper yet (ongoing or unpublished), which is
where registers matter most and which the owner's question about published randomised
trials leaves out; and whether the same holds for non-randomised designs.

### Verdict on the 95% target

On this sample AllSearch's PubMed route covers about 92 to 93% of Embase journal randomised
trials from 2016 to 2024, and about 94 to 95% only if every missing trial is registered in a
register it can search and the search finds it. That is borderline, not demonstrated. It also
says nothing about whether reviews include these trials (many are small regional-journal
studies that a reviewer may or may not want) or about search recall.

## To close the gap

1. Re-run with a random start in each area and a hand check of every miss.
2. Check the 35 in Embase and PubMed by title or DOI to separate true absences from matching
   errors.
3. See whether the trial registers (already searched by AllSearch) hold records for the
   missing trials: many regional-journal trials are registered in CTRI (India) or IRCT (Iran).
