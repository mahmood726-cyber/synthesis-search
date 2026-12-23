# Synthesis Search: an open-source tool that translates Ovid MEDLINE strategies to PubMed, and held-back tests that did not meet its agreed standard

**Article type:** Software.

**Author:** Mahmood Ahmad [OWNER TO CONFIRM: full author list and order]

**Affiliations:** Royal Free Hospital, London, United Kingdom; Tahir Heart Institute, Rabwah, Pakistan [OWNER TO CONFIRM]

**ORCID:** [OWNER TO CONFIRM: 0000-0001-9107-3704 or 0009-0003-7781-4478]

**Correspondence:** [OWNER TO CONFIRM: name and e-mail address to publish]

**Keywords:** Information Storage and Retrieval; PubMed; MEDLINE; Medical Subject Headings; Systematic Reviews as Topic; Software

## Abstract

**Background:** Search strategies for systematic reviews often contain errors. Many are written for Ovid MEDLINE, a subscription service. We describe a free tool that translates them and runs them on PubMed.

**Implementation:** Synthesis Search takes an Ovid MEDLINE strategy and, optionally, identifiers of studies already known to be relevant. It runs the translated search, shows which known studies are missed and at which line, and warns of some faults. It is open source (MIT licence) and runs in Python or as a single web page (https://github.com/mahmood726-cyber/synthesis-search).

**Methods:** We tested the translation three times on published strategies held back from development, comparing results with the original searches. Before the third test a stricter standard was agreed, but the test was run under the older one. We also planted mistakes in development strategies.

**Results:** *Translation test.* The third test did not meet the agreed standard: 22 of 33 strategies passed where 29 were needed (exact 95% interval for the share passing 0.48 to 0.82). The agreed scoring contract was not applied to this test, and the reason is not recorded. The test passed the older mark, which the first two tests failed. Counting refused strategies as finding nothing, the tool found 145 of 501, 528 of 732 and 869 of 926 included studies in the three tests. Some translations returned more than twice as many records as the original (at most 377 times), and some lost records without warning.

*Planted-mistake test.* Of 608 planted mistakes, 79 lost at least one included study. The tool warned of 48 of these before searching, 32 through checks added after first results were seen; 27 gave no warning and no unrecognised term. The warnings it gave on unchanged strategies in this test were not judged.

**Conclusions:** The tool can show where known studies drop out of a search, but it cannot replace Ovid MEDLINE or a trained searcher. It does not search Embase, has not been tried by searchers or compared with other tools, and has no archived release.

## Introduction

The search determines what a systematic review can find. Guidance expects several databases, including MEDLINE and Embase, to be searched [1], and no single database is sufficient: in one prospective study of 58 reviews, 16% of included references were found in only one database, most often Embase [2]. Search systems also differ in how well they support systematic searching [3].

Strategies often contain errors. Among 63 MEDLINE strategies from Cochrane reviews, 90.5% had at least one error and 82.5% had an error that could lower recall [4]. In 137 reviews with reproducible MEDLINE or PubMed strategies, 92.7% contained an error [5]. Peer review of search strategies is recommended, and the PRESS guideline gives a checklist for it [6]. Reporting guidance asks for full strategies to be published [7].

Software can help. Medline Transpose is a free web tool that converts strategies between Ovid MEDLINE and PubMed and recommends changes where no exact translation exists [8]. The Polyglot Search Translator converts search strings between database syntaxes; in a randomised trial, people using it were faster and made fewer errors on average than when translating by hand [9]. searchrefiner provides an environment for visualising and refining Boolean queries [10]. Including known relevant studies to check a search, and estimating recall relative to the studies that reviews included, are established ideas [11]. Large language models are also being used to draft Boolean queries from a review title or question; in one evaluation median sensitivity was 85% and the interviewed librarians judged that the queries could not be used without scrutiny [12].

Synthesis Search addresses a narrower problem: given an Ovid MEDLINE strategy and some known studies, what does an equivalent search on the free PubMed service find, which known studies does it miss, and where? Translating between Ovid MEDLINE and PubMed is not new [8]; what the tool adds is running the translation and tracing missed known studies to lines. This article describes the software and reports how far its translation can be trusted. We did not compare it with Medline Transpose, Polyglot, searchrefiner or any commercial product, and we make no claim of equivalence to any of them.

## Implementation

### Work flow

Figure 1 shows the steps. The user pastes a numbered Ovid MEDLINE strategy and, optionally, PMIDs of known relevant studies. Each line is parsed. Lines that cannot be read are refused with a reason, and a strategy whose final result depends on a refused line is not run. Translations that may lose records (for example, spelling out the endings of a three-letter stem that PubMed cannot truncate) are marked. The translated query is run through the US National Center for Biotechnology Information (NCBI) E-utilities (https://www.ncbi.nlm.nih.gov/books/NBK25501/). For each missed known study the report names the lines it fails to match and lists its Medical Subject Headings (MeSH). Table 1 summarises the functions.

**Table 1.** Functions of Synthesis Search, version 0.1.0.

| Function | Single web page | Python version |
|---|---|---|
| Translate Ovid MEDLINE to PubMed; refuse unreadable lines | Yes | Yes |
| Report known studies found and missed, and failing lines | Yes | Yes |
| Fault checks and list of terms PubMed does not recognise | Yes | Yes |
| Hold back some known studies and report only their count | No | Command line only |
| Record count for each line | Yes | Yes |
| Suggest subject headings carried by missed studies | Yes | Yes |
| Find a MeSH heading; headings of known studies; preview a line; follow citations | Yes | No |
| Export all records (.nbib) or PMIDs, up to 10,000 | Yes | Yes |
| Search ClinicalTrials.gov and group results by trial | Yes | Yes |
| Europe PMC; other trial registers; import of WHO ICTRP files | No | Yes |
| Compare two saved runs | No | Yes |

ICTRP, International Clinical Trials Registry Platform; PMID, PubMed identifier.

Figure 2 shows a result page and Figure 3 the explanation of missed studies. A 95% interval is shown for the share of known studies found, with a warning that studies used to write the search prove little. Each Python run saves a receipt (PubMed build, fingerprints of the strategy and query, and the result list up to 10,000 records) so that a run can be described and compared later.

### Architecture, requirements and privacy

The Python package needs Python 3.11 or later (developed on 3.13) and no third-party libraries to run; tests use pytest. The single file `app/synthesis-search.html` (about 323 kB) is a JavaScript port that opens from disk in a browser (tried in Chrome only). The port is checked against recorded outputs of the Python code. In a test with simulated replies, the page contacted only the NCBI E-utilities host for a PubMed search; a registry search also contacts ClinicalTrials.gov. The user's strategy is sent to NCBI to be run. No e-mail address is sent. NCBI's usage rules apply, and large runs are restricted to off-peak hours. A register in the repository records access routes and terms for 45 sources; most of them are not searched by the tool.

The WHO portal is not searched automatically: the user exports a file and the Python version reads it. Permission letters to source owners have been drafted but not sent.

## Methods of testing

### Material

CLEF TAR 2019, Task 2 [13] (https://github.com/CLEF-TAR/tar, commit dbc13d02, MIT licence) gives Cochrane review search strategies in Ovid syntax, the records each search returned, and the studies included. Intervention-review topics were used for development and the first test; diagnostic test accuracy (DTA) topics for the second and third tests.

### Measures

For each translated topic: the share of the original records still in PubMed that the translation retrieves. Also: strategies translated out of those eligible; included studies retrieved (in translated topics, as pre-specified, and, as a post hoc analysis, with the listed included studies of refused topics counted as missed); and widening, the number of records returned up to the estimated search date divided by the number of original records. A refusal retrieves nothing.

"Included studies" in the benchmark are counted as the PubMed records listed as included, so a study with several reports may count more than once.

### Held-back tests

Each test had a protocol in the repository naming the translator commit, with one scored run. All three protocols used this pass mark: median share at least 0.99, at least 9 in 10 translated topics at 0.90 or above, and at least 4 in 5 topics translated. The protocols were committed before the runs (repository history), but none was time-stamped by an outside party, so their dates rest on the repository alone.

Two points qualify these tests. First, the first test's mark was relaxed after development results were seen (from no topic below 0.90 to 9 in 10), and two of its 18 topics were later found to have been displayed before the translator was written. Second, and more important, **the scoring contract agreed for the third test was not applied to it.** On 30 November 2026, after tests 1 and 2, the author set, in a written scoring contract, that on the sealed topics a strategy would pass only if it was translated, retrieved at least 99% of the original records still in PubMed and returned at most twice as many; that at least 34 of 39 topics (by the same rule, 29 of 33) had to pass, with no loss unaccompanied by a warning; that the protocol would first be registered outside the repository; and that the sealed topics would not be opened until 63 of 70 strategies already seen passed. The third test was run on 4 December under the earlier pass mark, with only 40 of 70 seen strategies passing and no external registration. The repository holds no decision to waive the contract [OWNER TO CONFIRM: whether and why it was waived]. We also report its result under the protocol actually used. The contract's topic conditions were applied to all three tests afterwards; for tests 1 and 2, which preceded the contract, this is descriptive only. Of the contract's requirements, the topic conditions and the count of passing topics can be checked after the fact (and fail in test 3); the requirements for external registration and for the entry gate were not met; the requirement of no unwarned loss was met in test 3 (no translated topic retrieved under 99%).

None of the protocols is registered outside the authors' repository. Strategies written in PubMed syntax (8 topics in test 2, 6 in test 3) were left out by an eligibility rule stated in the protocols before the runs; no such count is recorded for test 1. Because the choice of exclusion affects the contract count, Results shows it both ways.

### Planted mistakes

A protocol and script committed on 8 December 2026 (commit ceca6fa) plant at most one mistake of each of 11 kinds into the 63 strategies of the development, test 1 and test 2 sets that translate unchanged (the sealed set was not read) and ask whether the tool notices, in three ways: a new warning before any search; a term PubMed reports it cannot find; and included studies going missing. A planted mistake counts as harmful if the changed strategy loses at least one included study that the unchanged translation finds. For harmful mistakes the protocol also gives the chance that a searcher holding 5 or 10 of the found studies, chosen at random, would see at least one missing. No pass mark was set. Because the translator was tuned on these strategies, and published strategies may contain mistakes of their own, the results describe the checker, not searchers' real mistakes.

What was fixed before results were seen, and what was not, rests on the repository history. The protocol and script were committed before the warnings were counted (commit 6578a02, four minutes later) and before any planted mistake was searched on PubMed (12 December 2026, code 48dab96; results committed as 0114fd0); neither file changed between ceca6fa and the public commit of 12 December (50c8806). The checker did change. After the warnings had been counted, two checks on AND and OR were added (post hoc, so exploratory). Their own protocol, committed before their single test run (commit 03a28fa), designed the rules on the development strategies and tested them on the 46 other translatable strategies, with mistakes planted by the same rule. A check was kept if it warned on at most three unchanged strategies. The denominators (42 and 43) are the strategies among the 46 in which a change of that kind could be planted, since a mistake is planted only where a line of that kind exists. The searched test used the changed checker, although the first protocol says that changing the checker after reading results makes these strategies development material for the change. We therefore also give, from the two saved result files, what the original checker would have flagged (our comparison, post hoc). A third rule, on AND over a range of lines, was added after the searched results (protocol commit c8dcbbe, code f323807) and is not counted in them.

A separate protocol, also committed on 8 December (commit c867de1) and run on 12 December (code 48dab96), tests the suggestions of subject headings for missed studies: a heading whose removal loses an included study is taken out of a strategy, and we record whether its name is suggested. One of the 63 strategies failed with a rate limit from PubMed and was run again the same morning.

### Verification

The automated tests of the described version passed (commit 48dab96: 1,086 passed, 2 skipped), and the JavaScript port agreed with recorded outputs of the Python code in all cases. The numbers in Tables 2 to 4 and the results on planted mistakes and heading suggestions were recomputed from the saved result files with scripts supplied as supplementary files. The held-back tests are single-use and were not repeated; the PubMed searches behind the saved results were not repeated.

### Use of artificial intelligence

Claude (Anthropic), used through Claude Code, assisted in writing the translator and its tests, in writing the protocols and scoring and planting scripts, in running them, in checking numbers and references, and in drafting the article. Commit records name Claude Sonnet 5.5 [OWNER TO CONFIRM all models and versions used]. No AI system is used by the tool itself when it runs. The author is responsible for the content.

## Results

### Held-back tests of the translator

Table 2 and Figure 4 give the results.

**Table 2.** Three tests of the translator on strategies held back from development. The contract rows come first because the contract, not the older mark, is the standard set for the third test. Rows marked (R) are post hoc.

| Measure | Test 1: intervention, 28 Nov 2026 | Test 2: DTA, 29 Nov 2026 | Test 3: DTA sealed set, 4 Dec 2026 |
|---|---|---|---|
| Scoring contract | Not yet agreed; descriptive only | Not yet agreed; descriptive only | Agreed for this test, **not applied; the test fails it** |
| Topics meeting all three contract topic conditions (needed under the contract's rule) | 3 of 18 (17 of 18) | 19 of 32 (28 of 32) | **22 of 33 (29 of 33)** |
| Same, with PubMed-syntax topics counted as failures (needed) | not recorded | 19 of 40 (34 of 40) | 22 of 39 (34 of 39) |
| Exact 95% interval for the share meeting all conditions | 0.04 to 0.41 | 0.41 to 0.76 | 0.48 to 0.82 |
| Translated topics returning more than twice the original records | 5 of 10 | 4 of 24 | 7 of 29 |
| Median widening (largest) | 1.87 (6.2) | 1.35 (376.6) | 1.37 (11.4) |
| Translated topics under 99% of original records | 2 of 10 | 1 of 24 | 0 of 29 |
| Eligible topics | 18 | 32 (8 more in PubMed syntax) | 33 (6 more in PubMed syntax) |
| Translated | 10 | 24 | 29 |
| Median share of original records | 1.000 | 0.9998 | 1.000 |
| Translated topics at 0.90 or above | 8 of 10 | 23 of 24 | 29 of 29 |
| Lowest share | 0.137 | 0.000 | 0.993 |
| Pooled share of original records | 0.841 | 0.971 | 0.9995 |
| Included studies retrieved, translated topics only | 145 of 146 | 528 of 529 | 869 of 869 |
| Included studies retrieved, refused topics counted as missed (R) | 145 of 501 | 528 of 732 | 869 of 926 |
| Translator commit | 774990a | 265b2b4 | cb94b2c |
| Verdict under the older pass mark that the protocol used | Fell short | Fell short | Passed (secondary; not the agreed standard) |

DTA, diagnostic test accuracy. "Needed" is the smallest number of passing topics whose exact one-sided 97.5% lower bound exceeds 0.70, the contract's floor; for tests 1 and 2 it is shown only for comparison. Included studies are those listed in the benchmark; the refused-topic counts (355, 203 and 57) are listed studies, some of which may no longer be in PubMed. The figures for translated topics only exclude all studies in refused topics, so they are conditional on the translator accepting the strategy and cannot be read as a share of all included studies.

Test 1 failed mainly on refusals: seven of the eight untranslated strategies used a stem of fewer than four letters before a truncation mark, which PubMed cannot search. Without the two topics seen beforehand, 8 of 16 were translated; the verdict is unchanged. In one topic, two pieces of Ovid syntax were searched as ordinary words without any warning, and only 14% of original records were retrieved. A second test 1 topic retrieved 88%; the losses were traced to one line and not examined further.

In test 2 one translation retrieved none of the original records, again silently: the instruction "remove duplicates from" was searched as words.

**Test 3 fails the scoring contract agreed for it**: 22 of 33 topics met the three conditions, against 29 of 33 needed; counting the six PubMed-syntax topics as failures gives 22 of 39, against 34 needed. Seven translated topics returned more than twice the original records and four were refused. No translated topic lost more than 1% of records. The tests also show that high retention is bought with wide searches: a search returning more than twice as many records as the original, and up to 377 times as many, is a practical cost to a searcher who must screen them, and is a failure of equal weight to a lost record. The translator had also been changed after test 2 in response to its failures, so test 3 shows that those fixes carried over to further strategies from the same collection and review type; it is not an independent replication.

Two qualifications apply to all three tests. First, a silent fault found afterwards was present in the translator throughout: publication-type headings were searched as subject headings, which finds nothing in PubMed. In the test 1, 2 and 3 sets, 5 of 18, 4 of 32 and 3 of 33 strategies use such a heading; the scored results were not changed. Second, the tests used earlier versions than the one described here. On 5 December the same topics, by then seen, were measured again at commit 1ede176 (not a test): 18 of 18, 28 of 32 and 29 of 33 strategies translated, and 8 of 18, 23 of 32 and 22 of 33 met all three contract topic conditions, still short of 17, 28 and 29. Included studies found in translated topics were 501 of 501, 672 of 672 and 869 of 869. The first two comparisons mix many changes to the translator.

### Development figures

On 35 development topics with 787 included studies in PubMed, the translator at commit 1ede176 translated 32 and refused 3 (which held 23 included studies). The translations retrieved 762 of 787 (96.8%), or 762 of 764 among translated topics. The median number of records was 1,868, against 739 for the original searches (record counts include records added since). These topics were used to correct the translator.

### Planted mistakes

**Warnings before searching, original checker.** In the 63 translatable strategies, 608 mistakes were planted and 168 (27.6%) drew a new warning before any search. This pooled figure has no meaning as "share of mistakes caught", because the kinds were planted in unequal numbers and are not a sample of real mistakes. Table 3 gives the result by kind (Figure 5). All of a line left out (57 of 57), a wrong line number (56 of 56) and a repeated term (55 of 55) were flagged; the last is harmless to a search. None of the eight other kinds was flagged: misspelt words or headings, swapped AND and OR, dropped explosion or truncation, narrowing to title only, or an omitted term. The unchanged published strategies already drew 14 warnings, which were not judged.

**Table 3.** First part of the planted-mistake test: mistakes planted in the 63 translatable strategies of the development, first and second tests, and those drawing a new warning before any search (checker at commit ceca6fa).

| Kind of planted mistake | Planted | Warned |
|---|---|---|
| A line number left out of a joining line | 57 | 57 |
| A wrong earlier line number | 56 | 56 |
| A term written twice (harmless) | 55 | 55 |
| Two letters swapped in a text word | 63 | 0 |
| Two letters swapped in a subject heading | 53 | 0 |
| AND changed to OR | 58 | 0 |
| OR changed to AND | 56 | 0 |
| Explosion dropped | 56 | 0 |
| Truncation dropped | 62 | 0 |
| Narrowed to title only | 37 | 0 |
| One alternative left out of an OR | 55 | 0 |
| **All kinds** | **608** | **168** |

The unchanged strategies drew 14 warnings from this checker. The later checker used for Table 4 drew 17 on the same 63 (see below), so the two counts differ by 3; the saved files do not itemise the 3. Besides the AND and OR checks, the checker also gained a warning when a line number would be searched as a word (commit b3a3ee2). Neither count was judged, so neither is a false-alarm rate.

The two checks added afterwards for AND and OR (post hoc) were tested once on 46 strategies not used to design them. They flagged 23 of 42 changes of OR to AND (55%; exact 95% interval 39% to 70%) and 14 of 43 changes of AND to OR (33%; 19% to 49%), with warnings on unchanged strategies in 1 of 46 (a false alarm, because that review joined two whole searches with OR). These figures are exploratory, from strategies on which the translator had been tuned.

**Harm on PubMed.** Of the 608 planted mistakes, all were searched and 79 (13.0%) were harmful. The checker of commit 48dab96, which includes the AND and OR checks, warned of 48 of the 79 before searching. PubMed named an unfound term for 4 more, and 27 showed neither sign (Table 4). The original checker would have warned of only 16, all line-number mistakes, leaving 59 with neither sign. OR typed as AND was the largest source of harm (48 of the 79) and of harm with no sign (16 of the 27). The 48 warnings are not a held-back result: 32 are for OR typed as AND, from a check designed after the first results, partly on these strategies.

**Table 4.** Planted mistakes searched on PubMed: those that lost at least one included study (harmful) and what signalled them. The last two columns divide the harmful mistakes that the later checker did not warn of.

| Kind of planted mistake | Planted | Harmful | Warned, original checker | Warned, later checker (post hoc) | Unfound term only | Neither |
|---|---|---|---|---|---|---|
| OR changed to AND | 56 | 48 | 0 | 32 | 0 | 16 |
| A wrong earlier line number | 56 | 13 | 13 | 13 | 0 | 0 |
| Two letters swapped in a text word | 63 | 3 | 0 | 0 | 2 | 1 |
| Explosion dropped | 56 | 3 | 0 | 0 | 0 | 3 |
| Truncation dropped | 62 | 3 | 0 | 0 | 0 | 3 |
| A line number left out | 57 | 3 | 3 | 3 | 0 | 0 |
| Two letters swapped in a subject heading | 53 | 2 | 0 | 0 | 2 | 0 |
| Narrowed to title only | 37 | 2 | 0 | 0 | 0 | 2 |
| One alternative left out of an OR | 55 | 2 | 0 | 0 | 0 | 2 |
| AND changed to OR | 58 | 0 | 0 | 0 | 0 | 0 |
| A term written twice (harmless) | 55 | 0 | 0 | 0 | 0 | 0 |
| **All kinds** | **608** | **79** | **16** | **48** | **4** | **27** |

Zero harm does not mean no cost. Only lost included studies count as harm, so a mistake that floods the results shows none: AND changed to OR returned a median of 312 times as many records as the unchanged translation, and more than twice as many in 56 of 58 cases. A wrong line number returned more than twice as many in 25 of 56. For the 27 harmful mistakes with neither sign, a searcher holding 5 of the found studies, chosen at random (or all of them where fewer than 5 were found), would on average have had a 66% chance of seeing one go missing, and with 10 (or all) a 79% chance. PubMed named an unfound term for 42 of all 63 misspelt words and all 53 misspelt headings, harmful or not; this appears only after a search. The later checker also drew 17 warnings on the 63 unchanged strategies, against 14 for the original checker (Table 3); these were not judged. Several kinds had only 2 or 3 harmful cases. The 79 harmful mistakes came from 52 strategies and are not independent.

The rule on AND over a range of lines, added after these results, was tested on 46 strategies not used to design it (the pooled planted-mistake counts had been seen). It drew no warning on unchanged strategies and warned of 3 of 42 planted OR-to-AND mistakes that no earlier rule had flagged, 2 of which were harmful. This count is partly built in, because planting turns any such range joined with OR into one joined with AND.

### Heading suggestions

Of the 63 strategies, 12 had a heading whose removal lost an included study. Its name was suggested in 7 of the 12 (58%; exact 95% interval 28% to 85%): 3 of 7 exploded headings and 4 of 5 others. A median of 8 headings was shown, the most shown for any one line, so the searcher still has to choose. This is a small sample of the easiest kind of gap for the rule.

### A look at newly fetched published strategies

On 12 December 2026, after the version described here, a later version of the tool was run on Ovid MEDLINE strategies from Cochrane reviews newly taken from PubMed Central (heart and stroke topics; protocol fixed before any review was fetched, and amended after fetching but before the tool was run, to include supplement files). Of seven reviews with a usable strategy, one strategy was refused. In the other six, the translations retrieved 377 of 396 PubMed records cited as reports of included studies (one study can have several reports). This is not a test of agreement with the original searches, which were not available, and these reviews have since been used to change the tool.

### Two examples

The live run of the development example CD010355 returned 58 records and all 6 known studies, in both versions (Figure 2). The development topic CD012347 returned 117,414 records and 9 of 11 known studies; the report showed that the two missed trials failed to match the lines defining mental disorders (Figure 3).

## Discussion

**Principal findings.** The translator did not meet the standard set for it. In the one test run after the standard was agreed, 22 of 33 topics met the contract's topic conditions where 29 were needed, mainly because seven translated topics returned more than twice the original records and four strategies were refused.  The two earlier tests fell short of that mark. In all three tests, topics where the translator accepted the strategy mostly retained nearly all of the original records still in PubMed (median share 1.0 in tests 1 and 3 and 0.9998 in test 2), but the tested versions refused 12% to 44% of strategies (4 of 33 in test 3, 8 of 32 in test 2 and 8 of 18 in test 1), sometimes returned many times more records, and in held-back tests lost records without a warning (one topic in test 1, one in test 2). Further silent faults were found by inspection (listed in the repository), and others probably remain. In the planted-mistake test the original checker flagged wrong or missing line references and repeated terms and nothing else. With checks added afterwards it warned of 48 of 79 harmful mistakes, and 27 showed no warning and no unfound term.

**What can and cannot be said.** The tests do not show that the tool helps a searcher; nobody has tested it with searchers. They show that, for strategies of the kind in the collection, a translated search often finds known studies that the original found, and they show where it does not. Because the third test was run without meeting the entry gate (40 of 70 seen strategies passing against 63 required), the sealed material is spent and cannot be used again as unseen. Until a new, registered test on new strategies is done, the third test should be read as the result of a tune-and-test sequence on strategies of one kind, not as an estimate of performance on a searcher's own strategy.

A user should therefore read the notes and warnings, compare line counts with Ovid where possible, treat a missed known study as a prompt to look, and not treat finding all known studies as proof of completeness.

### Limitations

- Only Ovid MEDLINE strategies are translated, and only PubMed is searched for them. There is no Embase, CENTRAL or Web of Science, and the tool cannot show what they would add.
- The test collection comes from one organisation and period. All included studies lie within the original MEDLINE results by construction.
- Topics are not fully independent: two test 2 topics (CD011975 and CD011984) have identical strategies, so the intervals are probably too narrow.
- The version described has had no test of agreement with original search results on unseen strategies; the later look at six published reviews measured only retrieval of the PubMed records of their included studies' reports.
- Agreement with an old search is not recall of all relevant studies. PubMed has changed since the searches were run.
- The collection is public, and the AI system that helped write the translator may have seen it in training.
- Of 63 translatable benchmark strategies, 30 are marked as not searched exactly as written.
- Most Ovid limits are not translated. Language and human limits are, and the human limit leaves out recent records not yet indexed.
- Suggestions of extra subject headings for missed studies are weakly measured (12 removed headings), and in the one real run examined most did not fit. The accuracy of links between trials and papers has not been measured.
- No real searchers and no screen reader have tested the interface. Reviews recorded in the repository used simulated personas.
- The test pastes of Ovid history output were written by hand, not copied from Ovid.
- The tool depends on NCBI services and on PubMed's query behaviour, which can change.
- The same person developed the software, wrote the protocols, ran the tests and wrote this article, with an AI assistant. The protocols and scoring scripts are committed in the repository, but no outside party time-stamped or checked them.
- The sealed test set has been used and cannot serve as unseen material again; no new registered test has been run, and the third test cannot be repaired after the fact.
- Counts of refused-topic included studies are listed studies and may include studies no longer in PubMed.
- The references were chosen by the author and not by a systematic search of the literature, so related work may be missing. No comparison with Medline Transpose, Polyglot, searchrefiner or any other tool was made.
- Planted mistakes come from strategies on which the translator was tuned and are not a sample of real mistakes. The checker was changed after the first results, so its warnings in the harm test are post hoc. Harm counts lost included studies only, not extra records, and no false alarm on an unchanged strategy was judged.

### Future work

The next steps, none done, are: a planted-mistake test of the current checker on strategies not used in development, with its false alarms judged; a new test on newly published strategies whose original results are exported by someone with Ovid access, with its protocol registered outside the authors' repository before the run and its entry gate checked; a usability study with information specialists (a protocol is in the repository); and a release with an archived DOI.

## Availability and requirements

- **Project name:** Synthesis Search (package name `allsearch`).
- **Project home page:** https://github.com/mahmood726-cyber/synthesis-search
- **Version described:** 0.1.0. The software checks reported here were run at commit 687e5a8 (8 December 2026) and repeated at commit 48dab96 (10 December 2026), which is also the code of the searched planted-mistake and heading tests. The public repository had moved to commit 1609671 by 12 December 2026, adding, among other changes, further warnings, suggestions of words from missed studies and the saved results of the tests; the software checks and evaluations reported here were not repeated on it. On 22 December 2026 the Python tests were run at the current head of the repository (commit 946d980) and gave 1,130 passed and 2 skipped; no number in this article depends on that run, because every result above is recomputed from saved result files, and the script that checks the numbers found no mismatch against that commit. No release tag, archived release or DOI exists yet [OWNER TO CONFIRM: tag a release and archive it, for example on Zenodo, before submission].
- **Operating systems:** developed and tested on Windows; the code is Python and JavaScript. Other systems not tested.
- **Programming languages:** Python, JavaScript.
- **Requirements:** Python 3.11 or later, or a web browser (tested in Chrome); internet access to NCBI.
- **Licence:** MIT for the software and its text. Third-party benchmark data and search filters keep their own terms; the reuse terms of the filters have not been checked.
- **Restrictions for non-academic use:** none from the licence of the code.

## Abbreviations

AI, artificial intelligence; CENTRAL, Cochrane Central Register of Controlled Trials; DTA, diagnostic test accuracy; ICTRP, International Clinical Trials Registry Platform; MeSH, Medical Subject Headings; NCBI, National Center for Biotechnology Information; PMID, PubMed identifier; PRESS, Peer Review of Electronic Search Strategies.

## Declarations

**Author contributions (CRediT):** Mahmood Ahmad: conceptualization, methodology, software, validation, investigation, writing (original draft), writing (review and editing) [OWNER TO CONFIRM].

**Funding:** [OWNER TO CONFIRM: funding, or "No specific funding was received."]

**Competing interests:** The author is an editor of the journal to which this paper is submitted. The paper must be handled by an independent editor, with outside peer review, and the author must take no part in editorial decisions about it. The author developed the software described, wrote its test protocols, ran the tests and, with an AI assistant, wrote this article, so the results have not been checked by anyone independent of the software. No payment or other benefit from the software or from any search tool or database vendor is known to the author [OWNER TO CONFIRM, including any other interests].

**Ethics:** The work used published search strategies and bibliographic records. No people were studied; we did not seek ethics committee approval [OWNER TO CONFIRM].

**Data availability:** Test protocols, benchmark topic sets (MIT licence, from CLEF TAR 2019) and the saved result files from which every number in Tables 2 to 4 can be recomputed are in the repository (folders `docs`, `data/benchmark` and `reports`). Scripts that recompute the numbers from those files and check the references are supplementary files. A deposit with a DOI does not yet exist [OWNER TO CONFIRM].

**Code availability:** The software is at the repository above under the MIT licence; see Availability and requirements for the commits tested and for the absence of an archived release.

**Use of AI:** AI systems (Claude, through Claude Code) assisted in building and testing the software, according to the project records. Claude assisted in drafting this manuscript and carried out an internal pre-submission review and revision, which is not independent peer review. The author is responsible for the content [OWNER TO CONFIRM that they have checked it].

## Figure legends and figures

![Flow diagram: an Ovid MEDLINE strategy is parsed, translated to PubMed syntax and run; results are compared with known study identifiers; fault checks and the comparison feed a report.](figures/figure1_workflow.png)

**Figure 1.** Work flow of Synthesis Search.

![Screenshot of a results page: 58 records to screen, 6 of 6 known studies found with a 95% interval of 54% to 100%, no known studies missed, no strategy faults, followed by notes that only PubMed was searched and that a short list of known studies is a weak test.](figures/figure2_result.png)

**Figure 2.** Result page of the single-file web version for the development example CD010355, run on PubMed on 8 December 2026. The page states what was not searched and how little six known studies can show.

![Screenshot of two missed studies, a 2001 trial of one-session cognitive behavioural therapy and a 2014 trial of a breathlessness manual, each marked with the strategy lines it does not match and its indexed subject headings.](figures/figure3_missed.png)

**Figure 3.** Explanation of two missed known studies (PMIDs 11352373 and 25322078) for the development topic CD012347: the lines each fails and the subject headings on its record.

![Three bar charts for tests 1, 2 and 3. Strategies translated: 10 of 18, 24 of 32, 29 of 33. Meeting all three contract topic conditions: 3 of 18, 19 of 32, 22 of 33. Included studies found, counting refused topics as missed: 145 of 501, 528 of 732, 869 of 926.](figures/figure4_heldout.png)

**Figure 4.** Held-back tests of the translator. The scoring contract was agreed after tests 1 and 2 for use in test 3; it was not applied to test 3, which fails it. Contract results for tests 1 and 2 are descriptive. In the right-hand panel the listed included studies of refused topics count as missed.

![Bar chart of planted mistakes flagged before searching: all line left out, wrong line number and repeated term; none for misspelt words or headings, AND and OR swaps, removed explode or truncation, title-only narrowing or an omitted term.](figures/figure5_planted.png)

**Figure 5.** Planted mistakes that drew a new warning before any search (original checker at commit ceca6fa, before the AND and OR checks were added).

## References

References were checked against Crossref, DataCite, PubMed or the publisher's page.

1. Lefebvre C, Glanville J, Briscoe S, Littlewood A, Marshall C, Metzendorf MI, et al. Searching for and selecting studies. In: Cochrane Handbook for Systematic Reviews of Interventions. 2nd ed. Wiley; 2019. p. 67-107. doi:10.1002/9781119536604.ch4.
2. Bramer WM, Rethlefsen ML, Kleijnen J, Franco OH. Optimal database combinations for literature searches in systematic reviews: a prospective exploratory study. Syst Rev. 2017;6:245. doi:10.1186/s13643-017-0644-y. PMID: 29208034.
3. Gusenbauer M, Haddaway NR. Which academic search systems are suitable for systematic reviews or meta-analyses? Evaluating retrieval qualities of Google Scholar, PubMed, and 26 other resources. Res Synth Methods. 2020;11:181-217. doi:10.1002/jrsm.1378. PMID: 31614060.
4. Sampson M, McGowan J. Errors in search strategies were identified by type and frequency. J Clin Epidemiol. 2006;59:1057-1063. doi:10.1016/j.jclinepi.2006.01.007. PMID: 16980145.
5. Salvador-Oliván JA, Marco-Cuenca G, Arquero-Avilés R. Errors in search strategies used in systematic reviews and their effects on information retrieval. J Med Libr Assoc. 2019;107:210-221. doi:10.5195/jmla.2019.567. PMID: 31019390.
6. McGowan J, Sampson M, Salzwedel DM, Cogo E, Foerster V, Lefebvre C. PRESS Peer Review of Electronic Search Strategies: 2015 guideline statement. J Clin Epidemiol. 2016;75:40-46. doi:10.1016/j.jclinepi.2016.01.021. PMID: 27005575.
7. Rethlefsen ML, Kirtley S, Waffenschmidt S, Ayala AP, Moher D, Page MJ, et al. PRISMA-S: an extension to the PRISMA statement for reporting literature searches in systematic reviews. Syst Rev. 2021;10:39. doi:10.1186/s13643-020-01542-z. PMID: 33499930.
8. Wanner A, Baumann N. Design and implementation of a tool for conversion of search strategies between PubMed and Ovid MEDLINE. Res Synth Methods. 2019;10:154-160. doi:10.1002/jrsm.1314. PMID: 30067314.
9. Clark JM, Sanders S, Carter M, Honeyman D, Cleo G, Auld Y, et al. Improving the translation of search strategies using the Polyglot Search Translator: a randomized controlled trial. J Med Libr Assoc. 2020;108:195-207. doi:10.5195/jmla.2020.834. PMID: 32256231.
10. Scells H, Zuccon G. searchrefiner. In: Proceedings of the 27th ACM International Conference on Information and Knowledge Management. 2018. p. 1939-1942. doi:10.1145/3269206.3269215.
11. Sampson M, Zhang L, Morrison A, Barrowman NJ, Clifford TJ, Platt RW, et al. An alternative to the hand searching gold standard: validating methodological search filters using relative recall. BMC Med Res Methodol. 2006;6:33. doi:10.1186/1471-2288-6-33. PMID: 16848895.
12. Adam GP, DeYoung J, Paul A, Saldanha IJ, Balk EM, Trikalinos TA, et al. Literature search sandbox: a large language model that generates search queries for systematic reviews. JAMIA Open. 2024;7:ooae098. doi:10.1093/jamiaopen/ooae098. PMID: 39323560.
13. Kanoulas E, Li D, Azzopardi L, Spijker R. CLEF 2019 technology assisted reviews in empirical medicine overview. In: CLEF 2019 Working Notes. CEUR Workshop Proceedings, vol 2380; 2019. https://ceur-ws.org/Vol-2380/paper_250.pdf.

## Appendix 1. Reporting checklist

No established reporting guideline covers software that translates and checks search strategies. The items below are those a software article and an accuracy test of this kind should report.

PRISMA-S [7] applies to reports of reviews and is not claimed here: this article describes software and does not report a systematic review. Its principle, that every search be reported so it can be repeated, is applied to the examples and tests by giving commits, dates and saved result files. The references in this article were not found by a systematic search.

**Table A1.** Reporting checklist: each item and where it is reported.

| Item | Where reported |
|---|---|
| Purpose and intended users | Introduction; Discussion |
| Relation to existing tools; no untested comparison claims | Introduction |
| Version, commit, licence, repository | Availability and requirements |
| Requirements and tested platforms | Availability and requirements |
| Data sent to outside services | Implementation, privacy |
| Test material, source and version | Methods of testing, Material |
| Protocol fixed before testing, and departures | Methods of testing, Held-back tests |
| Development results separated from held-back results | Results |
| Failures and refusals counted | Table 2; Results |
| Automated tests | Methods of testing, Verification |
| Limitations | Discussion |
| Protocol registered outside the repository | No (stated as a failure of the third test) |
| Scoring rules applied as agreed | No for test 3 (Methods; Results; Table 2) |
| Result files and scripts to recompute the numbers | Data availability; supplementary files |
| References checked against bibliographic records | Reference list note |
| Competing interests, including editor of the journal | Declarations |
| Archived release with DOI | Not yet available |

## Appendix 2. Which PRESS 2015 elements the tool touches

PRESS [6] is a checklist for human peer review. This table is not a claim that the tool performs it.

**Table A2.** PRESS 2015 elements, what the tool does for each, and the evidence.

| PRESS element | What the tool does | Evidence |
|---|---|---|
| Translation of the research question | Nothing | Not applicable |
| Boolean and proximity operators | Flags some line-joining faults; approximates adjacency on PubMed | Planted-mistake results; 16 harmful OR-to-AND mistakes showed no sign |
| Subject headings | Refuses or marks some headings; suggests headings for missed studies | No misspelt heading warned before searching; removed heading suggested in 7 of 12 cases |
| Text word search | Lists terms PubMed does not recognise after a search | Unfound term named for 42 of 63 misspelt words |
| Spelling, syntax and line numbers | Refuses unreadable lines; flags faulty line references | All planted line faults flagged; no spelling mistakes flagged before searching |
| Limits and filters | Translates language and human limits; warns on some others | Not measured |
