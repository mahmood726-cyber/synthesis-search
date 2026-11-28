# Coverage: checks made after the run

2026-11-28, after the figures in [coverage.md](coverage.md) were seen. These are
observations, not outcomes named in the [protocol](coverage-protocol.md).

**Are "neither" records really absent?** From Greca_2023, Ali_2024, Endedijk_2021 and
Moran_2020, 8 unmatched records each (chosen with a fixed random seed) were looked up one
at a time by DOI. None of the 32 was found in PubMed or Europe PMC. Their DOIs include
publishers and journals in software engineering, education and ecology, which suggests
those reviews are outside medicine. We have not classified all reviews.

**What did Europe PMC add?** 174 studies, in 11 of the 64 reviews. Four reviews
(Cozim-Melges_2024 139, Moran_2020 10, Low_2023 8, Kapuka_2021 8) account for 165, and
every one of those that was traced came from Agricola (`AGR`), an agriculture index. The
other 9 were not traced.

**Check on matching.** The 8 studies the DOI-only check missed were all in one review
(Farisogullari_2023). We have not established why.

**What this meant at the time.** No health-only figure existed yet.

## Health reviews (added the same day)

Figures: the "By subject" table in [coverage.md](coverage.md). In the 42 reviews classed as
health, PubMed held 2,017 of 2,157 included studies (93.5%), Europe PMC alone added 7
(0.3%), and 133 (6.2%) were in neither.

- **The sample is lopsided.** 17 of the 42 reviews, with 1,049 studies, are in
  rheumatology (judged by words in their titles), many from one guideline programme
  (EULAR), and three titles appear twice. In the other 25 reviews, 1,020 of 1,108 studies
  were in PubMed, 7 only in Europe PMC and 81 (7.3%) in neither.
- **"Neither" includes matching failures.** The method check missed 2.2% of studies known
  to be present, so some of the 6.2% are probably in these sources.
- **Not yet examined:** what the 133 are.

## What the 131 studies in neither source are

Rules: [protocol](coverage-protocol.md), departure 2. Tables:
[coverage-gaps.md](coverage-gaps.md). The grouping below into abstracts is a further
observation made afterwards, from DOIs and titles.

| Group | Studies |
|---|---|
| Present after all (same title and year) | 5 |
| EULAR congress abstracts (DOI contains `eular`), most from one review (Webers_2022) | 37 |
| Other titles beginning with an abstract number | 3 |
| Conference proceedings papers (Crossref type) | 9 |
| Book chapters (Crossref type) | 5 |
| Other journal articles by Crossref type; some may also be abstracts | 65 |
| Unknown to Crossref, including malformed identifiers in the data | 7 |

- Crossref, which is free, has a record for 119 of the 126 still not found. This is close
  to guaranteed, because they were looked up by the DOIs in the data. It does **not** show
  that a search of Crossref would retrieve them.
- One sampled journal article (a 1998 questionnaire validation) was searched again more
  loosely and PubMed returned only later translations of it.
