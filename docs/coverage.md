# What each source holds

Run 2026-11-28 20:06 UTC. Rules: [coverage-protocol.md](coverage-protocol.md). Numbers: `reports/coverage.json`.

64 eligible reviews of 119 in the data, **all subjects, not only health**. 3,919 included studies; 125 included rows had no identifier and are left out.

**Not measured:** 55 reviews, with 7,420 included rows, fell below the protocol's rule that 90% of rows carry an identifier. The figures below describe the others.

| Held by | Studies | Share |
|---|---|---|
| Both PubMed and Europe PMC | 2,548 | 65.0% |
| Only PubMed | 0 | 0.0% |
| Only Europe PMC | 174 | 4.4% |
| Neither | 1,197 | 30.5% |

## By subject

Classed after the all-subject figures were seen, from titles only, by a separate AI agent ([protocol](coverage-protocol.md), departure 1).

| Subject | Reviews | Studies | Both | Only PubMed | Only Europe PMC | Neither |
|---|---|---|---|---|---|---|
| Health | 42 | 2,157 | 2,017 (93.5%) | 0 (0.0%) | 7 (0.3%) | 133 (6.2%) |
| Not health | 17 | 1,318 | 216 (16.4%) | 0 (0.0%) | 157 (11.9%) | 945 (71.7%) |
| Unclear | 5 | 444 | 315 (70.9%) | 0 (0.0%) | 10 (2.3%) | 119 (26.8%) |

Health reviews, median per review: only Europe PMC 0.0%, neither 2.3%.

All subjects, per review (median): only Europe PMC 0.0%, neither 5.7%.

## Check on the method

363 studies had both identifiers and were held by PubMed. Looking them up by DOI alone found 97.8% in PubMed and 97.8% in Europe PMC. How often a study with only a DOI is missed has not been measured.

## Limits

- Coverage, not search success: it says a source could be found to hold a study, not that a search would retrieve it.
- Subject classes were added after the fact and judged from titles alone.
- The included studies come from the reviews' own searches.
- Leaving out studies without identifiers probably overstates coverage.
