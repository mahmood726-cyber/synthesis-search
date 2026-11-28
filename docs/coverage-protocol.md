# What each source holds: protocol

Written 2026-11-28 after the identifier columns of the data had been counted, and before
any source was asked about any record. Later changes are listed under Departures.

## Question

Of the studies that systematic reviews included, how many does PubMed hold, how many
does Europe PMC hold, and how many only Europe PMC adds?

This is **coverage** (could a search of the source ever find the study), not search
success. The data hold no search strategies.

## Data

SYNERGY+ (CC0), https://github.com/asreview/synergy-dataset, commit
`7efde4a37bed9e8d71f19421b90eae3485184c4d`: the per-review `_ids.csv` files.

## Rules

1. An included study is a row whose `label_included` is 1.
2. A review is eligible if at least 90% of its included rows have a DOI or a PubMed ID.
   Rows with neither are left out and counted.
3. Rows of one review with the same identifiers count once. A study included by two
   reviews counts in each.
4. A source holds a study if it returns a record for its PubMed ID, or else for its DOI.
5. **Check on the method:** for studies with both identifiers that PubMed holds by
   PubMed ID, the share each source also returns by DOI alone is reported.
6. Reported: pooled counts (both, only PubMed, only Europe PMC, neither) and, per
   review, the share only Europe PMC adds and the share neither holds.

## Subjects

The primary result covers all eligible reviews, whatever their field, so it is not a
medical estimate. A health-only result will be added if the dataset's subject metadata
(`datasets.toml`, not yet downloaded) can class reviews. The class will be taken from
that metadata or, failing that, from review titles, without using per-review coverage.

## Limits

- The studies are those the reviews' own searches found, which favours large indexes.
- Identifiers come from the dataset's matching to OpenAlex; a wrong or missing one makes
  a study look absent.
- Leaving out studies without identifiers probably overstates coverage, since those are
  likely the hardest to find.
- A shared DOI (for example a supplement of abstracts) can count the wrong record.
- Europe PMC takes in PubMed's records, so "only PubMed" mostly reflects timing or
  matching.

## Departures

1. **2026-11-28, after the all-subject results and per-review figures had been seen.**
   `datasets.toml` (same commit) has no subject field, only each review's DOI and
   eligibility criteria. Review titles are therefore looked up on Crossref by that DOI.
   Because the author of this measurement had seen per-review coverage, a separate AI
   agent classifies the titles; it is given only numbered titles and the definition
   below, not review names or any result. Its answers are used unchanged.

   *Health:* the review's main question concerns human health or disease, health care or
   health services, mental health, or biomedical research on these, including animal
   models of human disease. *Not health:* everything else, such as software,
   engineering, education, ecology, agriculture or economics with no health question.
   *Unclear:* cannot be decided from the title; reported separately.

2. **2026-11-28, a further look at the health studies in neither source.** Rules set
   before any of those studies was looked at. Each is looked up on Crossref by DOI for
   its title, type, year, journal and language. It is then searched by title in PubMed and
   in Europe PMC. It counts as **present after all** in a source only if a returned
   record's title is identical to the Crossref title once case, accents, punctuation and
   spaces are removed, the title has at least 25 such characters, and the publication
   years differ by no more than one when both are known. The figures in `coverage.md`
   are not changed; this is reported beside them.

