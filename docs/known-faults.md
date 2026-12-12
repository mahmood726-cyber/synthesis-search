# Faults and limits

Kept so that nothing found is forgotten. Entries run from 2026-11-30 to 2026-12-05.

## Measured

| What | Result | Where |
|---|---|---|
| Unseen test of the translator (scored once) | Fell short: 10 of 18 topics translated; 8 of 10 at 0.90 or above | [heldout-results.md](heldout-results.md) |
| Second unseen test, diagnostic-accuracy strategies (scored once) | Fell short: 24 of 32 topics translated; 23 of 24 at 0.90 or above | [dta-results.md](dta-results.md) |
| Third test, sealed diagnostic-accuracy set (scored once, 4 Dec) | Passed the protocol's pass mark: 29 of 33 translated; 869 of 869 included studies found. Not the scoring contract's: 22 of 33 pass all three conditions ([contract-check.md](contract-check.md)). Re-measured 5 Dec after the publication-type fix: no share changed (see below) | [dta-sealed-results.md](dta-sealed-results.md) |
| Included studies found, 35 development topics | 762 of 787; the original searches found all | [scoreboard.md](scoreboard.md) |

## Silent faults found and fixed

Each raised no error and changed results.

| Fault | Seen in |
|---|---|
| Brackets inside a word emptied most of a long OR | CD008201 |
| PubMed's drug-class search left out narrower classes | CD008170 |
| `:` truncation and `.xs.` searched as words | CD006468 |
| Authors' notes in square brackets searched as words: 196 included studies lost | CD012069 |
| `remove duplicates from` searched as words: all original records lost | CD009044 |
| Numbered strategies searched as words, or combined by shifted line numbers | [review](review-2026-11-29.md) |
| Other misreadings: wildcards sent as text, damaged field labels, adjacency dropping fields, exclusions grown by PubMed | [review](review-2026-11-29.md) |
| Exclusions and whole concepts left out with no warning on the page; mistyped field labels, other databases' syntax and unpunctuated questions searched as words; slashes read as headings | [second review](review-2026-11-30.md) |
| Copying damage: invisible characters, bullets, long dashes, page numbers, wrapped lines, footers | [testing](testing.md) |
| A line number among other words (`1 2 or 3`, `1 or 2 humans`) searched as words; table bars and email quote marks in front of lines. Numbers are now warned about at the top, marks refused or removed (8 December 2026) | made-up pastes |

Each round of looking has found more: the second unseen test found one, and a review
found several. There are probably others.

## Open

- A line number searched as a word is warned about, not refused. A first version that refused it also
  refused one held-out strategy (CD011431), which was not read, so whether that was a real slip or a
  false alarm is not known.
- Ovid's saved-history header and results table are now read. The test pastes were written to follow
  Ovid's layout; none was copied from a real Ovid session.
- **Heading suggestions for missed studies are weakly measured.** When a heading was taken out of a strategy, its name
  was suggested in 7 of 12 cases ([results](suggest-results.md)). The suggestions list subject headings
  on the missed records that the strategy does not name, and cannot tell which idea a heading belongs to. In the
  one real run looked at (CD012347, lines about mental disorders), most suggestions did not fit the line.
- **`X not (X limited to …)` keeps far too much:** one published search gets 25,332 records from a line Ovid would
  keep small, because everything after NOT is narrowed ([results](date-fields-results.md)).
- **Some published searches are still refused:** 1 of 3 with Ovid date fields (`(1$ or 2$).ed.`), and one with more
  truncated words than PubMed can search. Date fields are otherwise read since 12 December 2026.
- **Trial filters are recognised only by `.pt.` terms naming trials;** other design filters still get heading
  suggestions. There are no word suggestions: they were mostly noise and were removed ([results](published-results.md)).
- **Some mistakes that lose studies show no warning:** 27 of 79 harmful planted mistakes showed neither a warning
  nor an unfound term, 16 of them an OR typed as AND ([results](seeded-results.md)). A rule added afterwards warns 3 of those 16 (`and/N-M`,
  [test](range-and-protocol.md)).
- Something written in a strategy is often not searched: 30 of 63 translatable benchmark
  strategies are headed "not as it is written".
- `limit to english language` and `humans` are translated since 3 December 2026 (`[la]`;
  `Humans[mh:noexp]`, which leaves out recent records not yet given MeSH); other limits are
  not, and PubMed strategies cannot be pasted. The effect on recall has not been re-measured.
- No other free tool has been properly compared: one strategy has been tried on the
  [OpenAlex website](openalex-first-look.md). The plan is in the
  [second review](review-2026-11-30.md).
- `.pt.` is searched as the exact publication type (`[pt:noexp]`) since 3 December 2026.
  Before, `[pt]` also took in narrower types: one line returned 7 times Ovid's count. Checked
  on 29 saved strategies (`reports/pt-exact.json`; development and held-out topics already
  scored): no original record lost, 389 of 221,671 records fewer. Exactness against Ovid's own
  counts has not been measured again.
- Above 250 truncated terms, truncated words are widened to their stems, which adds
  records. The limit is judged from one failure, not published by PubMed.
- `.dt.` is refused.

- Refused although Ovid accepts it: any strategy with one unreadable line, even an unused
  one; headings containing "and" or "or" without quotation marks (the message gives the
  quoted form).
- `labo?r` is searched as `labo*`, and a phrase such as `heart failure.mp.` as separate
  words: both wider than Ovid.

- The [local word rules](word-rules.md) (not in the search yet) can remove records Ovid
  would find: three such faults were seen and fixed in 13 strategies tried; `.tw.` and `.kf.`
  are not trusted unless assumed.
- Some translations are still far too broad: about 105 times the original (CD012347)
  and 11 times (CD010173, CD012120). Nothing limits breadth.
- A phrase holding a three-letter stem is searched as PubMed's exact phrase and may lose
  records (1 seen, CD008803). If PubMed does not know the phrase it returns nothing for
  it; the report lists such phrases.
- Refused in the second test's strategies after the fixes: `du.fs.`, `V?Q` (translated
  since 2026-11-30), `CT*`, `.ti. ab .`, and one strategy file with a stray bracket.
- The second test fell short on its own strategies. The retest on the sealed topics
  (2026-12-04) passed: 29 of 33 translated, 869 of 869 included studies retrieved; see
  [dta-sealed-results.md](dta-sealed-results.md). 4 of 33 are still refused.
- Three of the 35 scoreboard strategies are refused (see [scoreboard.md](scoreboard.md)).
- Record download covers PubMed only, at most 10,000 records for one search, and import
  into screening tools has not been tested.
- Three-letter stems are searched as three forms only and may lose records.
- Study links between PubMed and ClinicalTrials.gov: accuracy not measured.
- Coverage only ([coverage.md](coverage.md), [checks](coverage-checks.md)): in health
  reviews Europe PMC added 0.3% beyond PubMed and 6.2% were in neither. Of the 131 studies in neither,
  at least 40 are conference abstracts ([checks](coverage-checks.md)). What registries,
  regional databases and Crossref searching add is not measured.
- Besides an [unfinished OpenAlex comparison](openalex-comparison.md), no other search
  tool has been tested. Europe PMC
  was compared only on title words.
- WHO ICTRP is read only from files the user exports ([who-import.md](who-import.md)):
  its portal's robots.txt bars automation and the Web Service needs WHO's approval
  (request drafted, unsent). ISRCTN, CTIS and the older EU register are searched live (the CTIS search is undocumented
  by EMA and the EU register is read from its search page, so either may change).
  Its trials join the ClinicalTrials.gov results only on recorded register numbers, so
  uncross-referenced registrations are listed twice, and the joint list can be saved as a CSV but cannot be
  downloaded.
- Regional databases and OpenAlex are not searched: access or reuse terms are unresolved
  (see [source-register.md](source-register.md)).
- **Publication-type headings (found and fixed 2026-12-04).** Ovid lists "Randomized Controlled
  Trial", "Meta-Analysis", "Review", "Letter", "Comment", "Editorial", "Historical Article" and similar
  as subject headings, and `animal/` and `human/` as check tags. The translator searched them as MeSH
  (`"randomized controlled trial"[mh]`), which finds **0 records** in PubMed (measured the same day:
  `[pt]` found 676,416 for the first). Such a line silently searched nothing. It is now searched as
  `[pt]` (`[pt:noexp]` without `exp`) and the check tags as `Animals`/`Humans`, and the note says so.
  Every heading line of the four stored filters now finds records (27 queries checked live). **Not
  re-measured:** 14 of the 103 benchmark strategies use such a heading (DTA held-out 4 of 32, DTA
  sealed 3 of 33, intervention dev 2 of 20, intervention held-out 5 of 18), so their recorded
  results ([scoreboard.md](scoreboard.md), [dta-sealed-results.md](dta-sealed-results.md)) were
  produced by the older translator and may change. The sealed set cannot count as unseen again.
  The SIGN filters added earlier the same day carried the fault until this fix.

### Re-measurement of the publication-type fix, 2026-12-05
`reports/remeasure-*.json` (translator 1ede176, clean). The comparison for the DTA sealed set is clean, because
it was measured the day before the fix: one topic's query changed, no share changed. The intervention and
DTA held-out reports are from 28-29 November, so the changes below mix this fix with every translator
change since, and cannot be credited to it alone:
- Intervention held-out: all 18 topics translate (10 before), 17 at 0.90 or more (one at 0.883, CD000996),
  501 of 501 included studies found (145 of 146 before on the topics then translated). CD006468 went from share
  0.137 to 0.980 (that comes from the `:` truncation fix of 28 November, not from the publication-type fix).
- DTA held-out: 28 of 32 translate (24 before), all 28 at 0.90 or more, 672 of 672 included studies found
  (528 of 529 before). CD009044 changed from a silent total loss (share 0.0 in the old report) to a refusal.
These are re-measurements on topics already used for development or tests, so they are not unseen results.

### About the `commit` field in the report files
In `reports/fidelity-*.json` and `reports/remeasure-*.json` the top-level `commit` (dbc13d0...) is the commit of the
CLEF TAR data repository the original result sets were read from (`data/external/clef-tar`), not a commit of this
repository. The translator code is in `run.code_commit` (for example 1ede176 for the 5 December re-measurement,
8ef36c2 for the sealed test). The sealed protocol freezes translator commit cb94b2c; 8ef36c2 is the protocol commit
just after it, and `git diff cb94b2c 8ef36c2 -- allsearch` is empty, so the translator was the same.

## Sentence-like lines (10 December 2026)
A line of field-less words joined by and/or (six or more words in all, no quotes or brackets) now gets the same
warning as one long field-less term: "searched as separate words in all fields: is this a search line, or a question
or sentence?". Before, `statins and cardiovascular risk in older adults` read as two short terms and was not
warned about. Question starters (`what`, `does`, `how`...) are refused as before, with or without "?". Measured
before building: 0 of 2,465 lines in the development topics would be flagged (`docs` records the count here; sealed
set not read). It is a warning, not a refusal, because a real line such as `quality of life or wellbeing or happiness`
is also field-less words and will be warned about.

