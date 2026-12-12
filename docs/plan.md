# Synthesis Search: project plan

Draft 2, 2026-11-27. The direction is set out in [vision.md](vision.md): a search that can
be tested. First results: [xray-first-results.md](xray-first-results.md).

## 1. Goal

One search across PubMed, ClinicalTrials.gov, WHO ICTRP, regional databases and other
open sources. Results are shown as studies, not as a list of citations. No Embase.

### What "most powerful in the world" has to mean

We can only claim it where we measure it. Targets below are proposals, to be fixed
before any testing.

| Measure | Definition | Proposed target |
|---|---|---|
| Recall | Share of a published review's included studies that we retrieve | 95% or more, always reported next to a PubMed-only baseline |
| Completeness | Records retrieved against the count the source reports | 100%, or the shortfall shown on screen |
| Query fidelity | Our count against the source's own interface for the same query, same day | Exact match on a fixed test set |
| De-duplication | Precision and recall on a hand-labelled set | Precision 99.5% or more, recall 95% or more |
| Study linking | Correct registry-to-publication links | Precision 95% or more |
| Reproducibility | Re-running a saved search on the same snapshot | Identical record set, for sources whose terms allow storage |
| Speed | First results on screen | Under 5 seconds |

Without Embase we do not claim to match an Embase-inclusive search. One study reported
Embase had the highest recall of any single database, 85.9%
([Bramer 2017](https://link.springer.com/article/10.1186/s13643-017-0644-y)).
The benchmark in section 8 measures what we miss.

## 2. What would make it different

1. **Search receipt.** Every run records, per source: the exact translated query, date,
   data currency, count reported, count retrieved, and status
   (searched, partial, failed, manual step needed). No silent gaps or caps.
2. **Study-centred results.** Registry entry, preprint, journal article and results
   posting for one trial appear as one card.
3. **Missing-evidence view.** Completed trials with no linked publication are shown as such.
   "No link found" is never worded as "unpublished".
4. **Real Boolean search** with field tags, controlled vocabulary and truncation. Semantic
   search is an extra, labelled layer.
5. **Multilingual search** of regional literature, with machine translation labelled.
6. **Measured recall**, published, including failures.

Existing products overlap with parts of this. [Symmathy](https://symmathy.org/systematic-review-software)
advertises one query across PubMed, CENTRAL, ClinicalTrials.gov, LILACS, J-STAGE and
others (ICTRP was not listed in the search summary). We have not tested it, or Lens,
Epistemonikos, Trip or Elicit. A competitor review is a Phase 0 task.

## 3. Sources and access

Access decides the design. Terms for 43 sources were checked on 2026-11-27. The full
table, with evidence level and the rule for each, is in
[source-register.md](source-register.md), generated from `data/sources.json`.

| Route | Sources | Which |
|---|---|---|
| Index (local dated copy) | 4 | PubMed, ClinicalTrials.gov, SciELO, DRKS (records from 2025 only) |
| Live query | 9 | Europe PMC, OpenAlex, Crossref, DOAJ, J-STAGE, ISRCTN, OpenAIRE, DataCite, openFDA |
| Import the user's export | 9 | WHO ICTRP, CRiS, EU CTIS, LILACS, Global Index Medicus, African Index Medicus, IMEMR, WPRIM, Cochrane CENTRAL |
| Through ICTRP only | 8 | ANZCTR, CTRI, ChiCTR, jRCT, IRCT, PACTR, ReBEC, TCTR |
| Link out only | 9 | IMSEAR, AJOL, KoreaMed, CNKI, Wanfang, SinoMed, CyberLeninka, SID, Google Scholar |
| On hold | 4 | CiNii, IndMED, CORE, Semantic Scholar |

At the start, 13 of 43 can be searched automatically. Most regional databases cannot,
until their owners agree. The eight ICTRP-only registries also depend on a manual
ICTRP export unless WHO grants access.

Findings that change the design:

- **J-STAGE** bars machine-readable storage or caching for 24 hours or more. Saved
  searches keep its query and count, delete its records before 24 hours, and exclude
  it from the identical-rerun target.
- **OpenAlex** help pages say CC0, but its terms revised 2 October 2026 forbid
  unauthorised redistribution without written consent and do not mention CC0. It is
  live only until they clarify.
- **ISRCTN** records are CC BY, while its terms restrict building databases.
- **Semantic Scholar** restricts sharing its data, so it is not used.
- **CNKI, Wanfang and CyberLeninka** bar automated collection.

ICTRP currency differs by registry. On 2026-11-27 most were imported in November 2026,
but Iran was last imported 1 June 2026 and Lebanon 2 February 2026. The interface must
show this per registry.

### Routes

- **Index:** we hold a dated local copy, where terms permit.
- **Live:** we query the source at search time.
- **Import:** the user runs our translated query on the source site and uploads the export.
- **Link out:** we give the translated query and a link, and the receipt says "not searched".

We do not scrape a source against its terms. Permission requests move sources up a route
(drafts in [permission-letters.md](permission-letters.md), none sent).

## 4. Architecture

```
Browser app
   |
API server
   |-- Query builder: one query tree -> compiled per source, with lossy-translation warnings
   |-- Orchestrator: rate limits, retries, resume, date-slicing past result caps
   |      |-- Index connectors (PubMed, CT.gov, ICTRP, SciELO, OpenAlex subset)
   |      |-- Live connectors
   |      '-- File importers (RIS, nbib, XML, CSV)
   |-- Normaliser -> de-duplicator -> study linker -> ranker
   '-- Store: raw responses, records, studies, search receipts
```

| Part | Proposal | Reason |
|---|---|---|
| Backend | Python 3.13, FastAPI | Same stack as aact-cockpit |
| Records and receipts | PostgreSQL (DuckDB for local development) | Concurrent users |
| Text index (Phase 4) | OpenSearch | Boolean, field and proximity queries |
| Vectors (Phase 4) | Added only if the benchmark shows a recall gain | Avoid unproven weight |
| Front end | React and TypeScript | Large result sets, keyboard use |

**Connector contract.** Each connector declares its route, supported query features, caps,
rate limit, retention limit, licence, attribution text and currency date. A response that is partial,
HTML where data was expected, or schema-drifted fails closed. Each has recorded-response
tests and a daily live check.

**Data model.** `SearchRun` -> `SourceRun` -> `Record` (as received) -> `Report`
(de-duplicated) -> `Study`. Identifiers (PMID, DOI, registry IDs) are typed and
validated. Every merge and link stores its evidence and can be undone.

**Linking order.** Registry ID in publication metadata, then cross-registry secondary IDs,
then registry reference lists, then probabilistic matching, shown as "possible".

**AI use.** Suggests terms and translations, and drafts summaries linked to source
records. It never includes or excludes a study, and never creates a record.

## 5. Interface

- **Search:** plain-language or PICO entry that produces an editable Boolean strategy,
  with each source's version side by side.
- **Progress:** a live panel with one row per source.
- **Results:** study cards with design, status, size, countries, languages and linked
  reports. Table view for experts.
- **Filters:** source, region, language, design, status, year, results available.
- **Insight views:** unique contribution of each source, timeline, map, evidence gaps.
- **Outputs:** RIS, CSV, BibTeX, JSON, PRISMA flow, PRISMA-S search report.
- **Living search:** saved searches with "what is new since last run".
- **Standards:** keyboard operable, WCAG 2.1 AA, usable on a phone and on slow connections.

## 6. Reuse and net-new

Recon note: `find-related-repos.py` read a 7-project sample manifest
(local ProjectIndex folder, generated 2026-04-27). Its only matches were
ctgov-hiddenness-atlas and responder-floor-atlas (weak, token only). The fuller manifest
(2026-06-04, 529 projects) and the folders were checked by hand.

| Existing | State found | Plan |
|---|---|---|
| allmeta `search` | Four sources (Europe PMC, Crossref, OpenAlex, ClinicalTrials.gov), capped per source, browser only | Reuse ideas and export envelope; replace retrieval |
| allmeta `screen` | Screening app; June review notes title de-duplication slows badly past 50,000 records | Hand off through `sr-records-v1` |
| allmeta `citation-dedup`, `screen` de-duplication | Recall and precision not benchmarked | Starting heuristic; benchmark before use |
| allmeta `search-translator` | PubMed to Embase and CENTRAL syntax | Reuse mapping ideas; new targets |
| overmind `evidence/` | PubMed client, screening, PRISMA, hybrid ranking | Port `eutils.py` and `prisma.py` after review |
| aact-kit, aact-cockpit | AACT loading and DuckDB warehouse | Reuse for ClinicalTrials.gov |
| ctgov-search-strategies | Its own findings: PICO-only registry recall 44.8%; about 80% for specific non-oncology drug names. The README's 99% is retrievability of known IDs | Use as a warning and a test set |
| synthesis-global | Source-access notes; pilot on whether regional sources change review results | Becomes the regional validation study |
| auto-dedup-wasm | Folder holds only a README | Do not rely on it |

**Net-new:** query tree and compilers, connector framework, ICTRP and regional importers,
search receipt, study linker, study-centred interface, recall benchmark.

## 7. Phases

**Order revised 2026-11-27** after the
[research review](research/search-and-screening-2026-11.md): make measurement
trustworthy before adding sources, since each new translation adds unmeasured loss.
This order replaces the sequence of the table further down.

| Order | Build | Gate | Status |
|---|---|---|---|
| 1 | Retrieval of the original result set on every translated topic; wildcards; per-line losses | Freeze the translator, then score the unread Testing topics once ([protocol](heldout-protocol.md)) | Run twice on unseen strategies (28 and 29 Nov); fell short both times |
| 2 | Held-back known studies, exact intervals, run receipt, run comparison | A saved run can be audited and compared | Built, PubMed |
| 3 | Seeded-error test set, then an audit of published strategies | Checker sensitivity and false alarms published | Seeded errors [measured](seeded-results.md) 12 Dec; false alarms not judged; no audit of published strategies |
| 4 | Repair suggestions: headings, variants, truncation, restrictive blocks | Each shows gains and losses; nothing applied automatically | Not started |
| 5 | Browser interface and user testing | Registered trial protocol | Local test page built; no user testing |
| 6 | Citation searching, then registry linkage | Unique eligible studies per route | Not started |
| 7 | More databases, study cards, living reruns; semantic search last | Gain on held-out reviews | Not started |

Synthesis Search will not build a screening classifier for now; it will export clean records to
existing screening tools.

The original phase table, kept for scope and estimates:

Durations are rough estimates for one person with AI agents. Gates matter more than dates.

| Phase | Content | Gate to pass | Estimate |
|---|---|---|---|
| 0. Access and benchmark | Verify terms; send permission requests; ICTRP institutional request; build benchmark; competitor review; preflight script | Source register complete; targets frozen | 2-3 weeks, replies may take months |
| 1. Honest core (translator and X-ray for PubMed built) | PubMed, ClinicalTrials.gov, Europe PMC, OpenAlex live; ICTRP import; query builder; receipt; basic interface; RIS/CSV export | Counts match native interfaces; nothing silently capped | 4-6 weeks |
| 2. Studies | De-duplication, study linking, study cards, PRISMA outputs | De-duplication and linking targets met | 4-6 weeks |
| 3. Reach | SciELO, J-STAGE, ISRCTN, CTIS, DOAJ, Crossref, preprints; regional importers; multilingual terms | Each connector passes its contract; added unique yield reported | 6-8 weeks |
| 4. Power | Local index, semantic layer, ranking | Recall rises on held-out benchmark | 8 weeks or more |
| 5. Public service | Accounts, saved and living searches, public API, hosting, security review | Load, privacy and licence checks | 4-6 weeks |

### Phase 0 first tasks

1. `preflight.py`: call each candidate API once and record what actually answers.
2. Read and archive terms for every "not checked" and "third party" row.
3. Draft permission letters: BIREME (LILACS), WHO (ICTRP, Global Index Medicus), AJOL,
   Cochrane. Nothing is sent without approval.
4. Build the benchmark.
5. Test competitors on the same questions.

## 8. Benchmark

Status 2026-11-27: a 20-topic development set is frozen from CLEF TAR 2019. All its
relevant PMIDs lie inside the original MEDLINE results, so it tests query translation
only.

- Public screening datasets (CLEF TAR, SYNERGY) for a first baseline. They are built from
  mainstream indexes, so they flatter us and cannot measure regional or registry gain.
- A purpose-built set of reviews that searched regional databases and registries, with
  included studies checked by people. This is the harder and more important part.
- Split into development and held-out sets before tuning.
- Report per source: recall, unique studies, and effort (records per included study).
- Where a review used Embase, report which included studies we missed.

## 9. Risks

| Risk | Response |
|---|---|
| Terms forbid storing or redisplaying records | Retention limits enforced in code from the source register |
| Regional sources refuse or never reply | Import route; show them as not searched automatically |
| ICTRP and J-STAGE bar or restrict commercial use | The service stays free, with no advertising; recheck before any funding model |
| Source interfaces change | Contract tests, daily checks, visible failure status |
| Wrong merges hide studies | Favour precision; reversible merges; audit sample |
| Index size and cost | Live first; index only what the benchmark justifies. This PC's C: drive had 84 GB free, which should not be assumed enough |
| Personal data in registry contacts | Do not index or display contact details |
| Over-claiming | Publish claims only with a benchmark result behind them |

## 10. Static and dynamic

| Item | Static (written into the code) | Dynamic (read at run time) |
|---|---|---|
| Source list and route | Yes, versioned register | Status and currency |
| Query translation rules | Yes, tested | Vocabulary updates |
| Records and counts | Never | Always from the source or a dated snapshot |
| Benchmark gold set | Frozen, versioned files | Scores |
| AI suggestions | No | Generated, labelled |

## 11. Decisions needed

Decided 2026-11-27: the service is free. Read here as no charges and no advertising.

Working assumption until changed: systematic reviewers first; clinicians and the public later.

Open:

1. Hosting budget? Phase 1 can run on one PC or a small server.
2. Name. "Synthesis Search" is a placeholder and has not been checked for conflicts.
