# Features taken from other search tools

Written 2026-12-04 from library guides and papers about these tools (linked at the end), not from using
every tool. A feature is listed as **added** only if it is in the page now and has tests; "declined" says why.

Synthesis Search does one job: translate an Ovid MEDLINE strategy to PubMed, run it, and report what it measured.
Features were kept only if they help check or improve a strategy.

| Tool | Feature | What it gives a searcher | Status in Synthesis Search |
|---|---|---|---|
| Ovid | Search history with numbered lines, tick to combine with AND/OR/NOT | Build a strategy line by line | Already added (line editor, join buttons) |
| Ovid | Remove selected lines | Tidy a strategy | Already added (a used line cannot be removed; later numbers are rewritten and checked) |
| Ovid | Map term to subject heading, scope note, explode | Find the right MeSH heading | **Added**: "Find a MeSH heading" (heading, scope note, year; adds `exp Heading/` or its names as text words) |
| Ovid | Display records of a result set | See what a line finds | **Added**: "Preview records" on each line (first 10, 2 requests) |
| Ovid / PubMed | Search history kept for the session (PubMed: 8 hours) | Do not lose work | **Added**, off by default: "Keep my strategy and PubMed IDs in this browser" |
| PubMed | Advanced search builder with history and combine | Same as Ovid history | Already added |
| PubMed | Filters and date range | Narrow results | Already added (humans, English, years, four hash-checked RCT and review filters) |
| PubMed | Result list, "cited by", similar articles | Chase related records | **Added** in part: "Records citing or cited by my known studies" compared with the strategy. Similar articles declined (relevance is not measured) |
| MeSH on Demand | MeSH terms found in text | Start a strategy from an abstract | Declined: needs a text-mining service; the MeSH finder covers word-to-heading |
| Yale MeSH Analyzer | Grid of the MeSH headings carried by known articles | Find headings the strategy lacks | **Added**: "MeSH headings of my known studies" (up to 100 studies; flags headings the strategy does not name) |
| Polyglot Search Translator | Translate a strategy between databases | Reuse a search elsewhere | Not added: Synthesis Search translates Ovid MEDLINE to PubMed only, and other targets would need their own measurement |
| Polyglot / others | Cannot map controlled vocabulary between databases (MeSH to Emtree) | (a limit of those tools) | Synthesis Search does not search Embase, so it has the same gap and says so |
| searchRefiner | Visual view of a query, remove unneeded terms | Shorten a strategy | Declined for now: needs a record-level measure of what each term adds |
| SR-Accelerator | Word frequency, search refinement | Suggest terms | Partly there: the report says which known studies are missed and which line excludes them |
| Embase | Emtree and PICO forms | Structure a question | Not added: Embase is paid and Synthesis Search does not search it |
| Epistemonikos | Evidence matrix, broad syntheses | Find existing reviews | Declined: a different job |
| Cochrane Library | Search manager with MeSH explorer | Line-by-line search with MeSH | Covered by the line editor and MeSH finder |
| Europe PMC | Full text, preprints, grants | Wider coverage | Compared as a title-word search only ([coverage.md](coverage.md)); not a target of translation |
| Any | Alerts (RSS, saved searches by account) | Keep a search current | Declined: needs an account and a server; the page runs in your browser |

## What the new tools do not claim

- **MeSH finder** reads NCBI's MeSH records. It suggests; the line it adds is read and translated like any pasted line,
  and inverted names (with commas) and names with brackets are left out of the word line.
- **Known-study MeSH grid** matches heading names exactly. A broader exploded heading in the strategy may already cover a
  heading shown as missing. Records not yet indexed have no headings and are counted apart.
- **Citation chasing** uses PubMed's own citation links, which are thin for older papers and for references that are not in
  PubMed. A record outside the search is a lead, not a proven miss. At most 600 linked records are tested.
- **Preview** shows PubMed's own order, not relevance to your question.
- **Kept draft** is stored in this browser's local storage, only while the box is ticked, and is removed when unticked.

## Sources read

- PubMed help and library guides on its advanced search, history and filters: <https://pubmed.ncbi.nlm.nih.gov/help/>, <https://libguides.umn.edu/c.php?g=1463581&p=10886574>
- Ovid MEDLINE library guides (search history, combining, map to subject heading, explode and scope): <https://guides.library.ubc.ca/c.php?g=722674&p=5170698>, <https://libguides.exeter.ac.uk/c.php?g=687023&p=4912264>
- Polyglot Search Translator: <https://www.ncbi.nlm.nih.gov/pmc/articles/PMC9359691/>
- Systematic review search strategy development tools (preprint, not peer reviewed): <https://www.medrxiv.org/content/10.1101/2025.07.10.25331296v1.full>
- Epistemonikos: <https://www.ncbi.nlm.nih.gov/pmc/articles/PMC5624441/>; comparison with other databases: <https://bmcmedresmethodol.biomedcentral.com/articles/10.1186/s12874-024-02384-2>
