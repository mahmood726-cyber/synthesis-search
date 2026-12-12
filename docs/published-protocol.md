# The word suggestions on published searches: protocol, fixed before any review was fetched (2026-12-12)

A look at what the "Words you could consider" box shows on real published searches. It is not a pass/fail test.

## Reviews
PubMed Central, searched on 12 December 2026 (22 hits, all taken):

    "Cochrane Database Syst Rev"[journal] AND "open access"[filter] AND (heart[title] OR cardiac[title] OR
    coronary[title] OR hypertension[title] OR stroke[title] OR "atrial fibrillation"[title]) AND 2021:2026[pdat]

A review is used if PMC sends its full text, the text has an Ovid MEDLINE strategy with numbered lines, and its
references to included studies carry at least 5 PubMed IDs. With several MEDLINE strategies, the first is used.
**Amended after fetching, before the tool was run on anything:** newer Cochrane reviews keep strategies and study
tables in supplement files. These are taken from NCBI's open-access bucket (`pmc-oa-opendata`) and count as part of
the review's text. A script copies the strategy; it is not edited by hand. An extraction fault (text copied wrongly) is fixed in the
script, before the tool is run on any review.

## Known studies
Every PubMed ID in the references to included studies. None held back. Included reports with no ID are not counted.

## Run
Each strategy goes through the web page in Chrome, and through the Python version for the measures.

## Measures
1. Reviews used, and why the others were not. Strategies the tool refuses.
2. Known studies found and missed.
3. Reviews where the box appears, and words shown.
4. **Judged first, from the words alone:** does the word name the review's population, intervention or comparator
   as given in its title? One judge (an AI, not a searcher), so this is an opinion.
5. **Then measured:** add the word to its line (`or word.ti,ab.`): how many missed studies does the whole search now
   find, and how many more records must be screened?

Changing the word rule after reading these results makes these reviews development material.
