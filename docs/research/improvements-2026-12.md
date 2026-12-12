# What to improve next: a short look at research (12 December 2026)

A targeted, non-systematic look (PubMed, Consensus, web search) to add to
[the November review](search-and-screening-2026-11.md). Most items were read as abstracts or summaries.

## The main gap
In 137 reviews the commonest recall errors were missing synonyms (54.0%), missing word variants (49.6%) and
truncation (48.2%); bracket and operator mistakes were rare
([Salvador-Oliván 2019](https://doi.org/10.5195/jmla.2019.567)). The tool's checks are mostly about operators and
line numbers, and its suggestions for missed studies are subject headings only. Recent work on the AND/OR warnings
targets the rarer errors.

## Ideas, in order
| # | Idea | Basis | Cost and doubt |
|---|---|---|---|
| 1 | Suggest words from the titles, abstracts and keywords of **missed** known studies, including longer or shorter forms of stems already in the line | Objective term selection from known records ([searchbuildR](https://pmc.ncbi.nlm.nih.gov/articles/PMC11795901/)); `eutils.texts` already fetches these fields | No model, no key. May be noisy. Text-mining tools are not a replacement for a searcher: PubReMiner-built searches were generally less sensitive in 12 reviews ([Dullea 2026](https://doi.org/10.1002/cesm.70074)) |
| 2 | Without known studies: compare what the headings find and the free-text words miss, and show frequent words from that difference | Step used by [Bramer 2018](https://doi.org/10.5195/jmla.2018.283) to complete terms | Extra requests; not measured as an automatic aid |
| 3 | Deeper citation chasing with ranking (the tool does one step) | Across 66 reviews, multi-level chasing after PubMed raised mean sensitivity from 75% to 97%, adding a median 6,450 records ([BibliZap 2026](https://consensus.app/papers/details/w:1ecb9eb3-8291-4a43-8c36-420c1a0af209/)); it uses Lens.org data | Large screening load; data access and terms not checked |
| 4 | Optional model-proposed terms, each tested on PubMed | A model found all of 16 planted omissions ([Gitman 2025](https://consensus.app/papers/details/w:1c4ea8ff-63d8-45c1-b5f9-93a6d4f1087a/)); false alarms were not the measure reported | Needs a key and costs money; runs vary |

**Not to do:** let a model rewrite the strategy. On CLEF TAR, expert queries had recall 0.844; the best refinement
by a model from them had 0.706, with higher precision
([Wang 2025, Table 4](https://arxiv.org/abs/2505.07155), checked in the PDF).

## Before any of this can be claimed to work
All CLEF strategies used here have been seen. A fair test needs **new strategies with known included studies**, for
example Ovid appendices of recently published Cochrane reviews. No ready-made dataset of that kind turned up.
Collecting them means downloading files, which needs the owner's permission, and the protocol should be registered
outside this repository first.

## Not read
The preprint "Systematic Review Search Strategy Development Tools" (medRxiv 10.1101/2025.07.10.25331296) refused the
request (HTTP 403).
