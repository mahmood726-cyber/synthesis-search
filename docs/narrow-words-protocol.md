# Narrower word suggestions: protocol, fixed before the code, the fetch and the run (2026-12-12)

## Why
On [published searches](published-results.md) 5 of 56 suggested words named a concept of the review.

## The new rule
For each line that stops a listed known study and is not a trial filter, from the titles, keywords and abstracts of
those studies, offer only a word that:
- no word in the strategy matches, is not on the common-word list, has 3 or more letters, and
- shares a root with a word written in that line (or in the lines it combines). A root is what is left after removing
  one of these endings: ations ation ities ity ions ion ives ive ally ical als al ics ic ies ing ers er ed es is ia ae
  y s e a, or nothing. It must keep 3 letters (4 for any ending other than s and es).

At most 8 a line. The "other words" list is removed.

## Reviews
PubMed Central, newest first, the first 100 hits of:

    "Cochrane Database Syst Rev"[journal] AND "open access"[filter] AND (diabetes[title] OR asthma[title] OR
    cancer[title] OR pain[title] OR depression[title] OR pregnancy[title] OR infection[title]) AND 2021:2026[pdat]

None of them is in the six already seen. Eligibility, strategy copying and known studies are as in the
[published protocol](published-protocol.md). Every eligible review is used.

## Measures and mark
1. Words shown, by the new rule and by the old one, from the same run.
2. **Judged first, from the pair of words alone:** is it the same word in another number, tense or part of speech,
   meaning the same thing as the word in the line? One judge (an AI who wrote the rule), so this is an opinion.
3. **Then measured:** each word added to its line: missed studies newly found, and extra records.

**Mark, both needed:** (a) at least half of the words shown are judged the same meaning; (b) in at least 1 in 4 of the
reviews where a topic line stops a known study, a shown word gets a missed study back. If either fails, or fewer than
10 words are shown in all, the box is removed. The rule is not adjusted and run again on these reviews.

## Also reported
The [planted-word test](words-protocol.md) repeated on its old strategies, to show what narrowing gives up. It has no
mark here.
