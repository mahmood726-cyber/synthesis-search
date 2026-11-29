# Search X-ray: first results

2026-11-27, PubMed, 20 development strategies (CLEF TAR 2019, Training, Intervention).
The translator was corrected while looking at these topics, so these figures describe
development data and will be optimistic. The Testing topics have not been read.
*Correction, 2026-11-29: two of them had been displayed in the working session; see
[heldout-results.md](heldout-results.md#correction-two-topics-had-been-seen).*

## Translation and recall

| Measure | Result |
|---|---|
| Strategies translated | 15 of 20 |
| Included studies found, translated strategies | 247 of 250 |
| Included studies in all 20 topics | 286 (36 are in the 5 untranslated topics) |
| PubMed requests per full run | 43 |

The original searches retrieved every included study by construction, so this measures
how faithfully they were translated. It is not an improvement over them.
Numbers per topic: `reports/benchmark-dev.json`.

### Not translated

| Topic | Reason | Where the problem is |
|---|---|---|
| CD007868 | A line refers to itself | Strategy text in the benchmark |
| CD012521 | Syntax is not Ovid MEDLINE | Strategy text in the benchmark |
| CD012930 | `or/11-77` in a 24-line strategy | Strategy text in the benchmark |
| CD008201 | Two wildcards in one word | Translator limit |
| CD012223 | Wildcard inside a word | Translator limit |

We have not compared these files with the published reviews, so we do not know whether
the faults are in the reviews or arose when the benchmark was assembled.

### Since this run

Words with two wildcards, or a wildcard inside, are now translated, so 17 of 20
strategies compile (CD008201 and CD012223 added). Neither has been run against PubMed,
and the CD008201 query is about 24,700 characters, which PubMed has not yet been shown
to accept. The figures above are unchanged and describe the earlier translator.

## What the X-ray found

**A heading that returns nothing (CD010526).** Line 1 is `Dental cavity liners/`.
PubMed does not recognise it as a heading. NLM's lookup lists "Dental Cavity Liners" as
an entry term; the heading "Dental Cavity Lining" is a separate descriptor (D003736).
The missed study (PMID 16683683) is indexed under it.

| | Records | Included found |
|---|---|---|
| As written | 1,492 | 7 of 8 |
| Line 1 replaced with `Dental Cavity Lining/` | 1,647 | 8 of 8 |

Measured by hand before the last translator changes; the current report shows 1,493
records as written. We have not established whether the heading worked in Ovid in 2018.

**Cost of a line (CD010526).** `groups.ab.` alone adds 692 of 1,493 records and is the
only route to none of the 8 known studies. That is a prompt to look, not to delete it.

**Report:** `reports/xray/CD010526.html`.

## Held-back studies and comparing runs

The same search, with 3 of its 8 included studies held back:

| | Records | Tuning studies found | Held-back studies found |
|---|---|---|---|
| As written | 1,493 | 5 of 5 | 2 of 3 |
| Heading repaired | 1,648 | 5 of 5 | 3 of 3 |

The comparison reports 155 records added and none removed. This shows the mechanism and
is **not** a fair held-back test: the repair was already known from studying the missed
paper. With three studies, the interval is very wide in any case.
Reports: `reports/xray/CD010526-heldback.html` and `CD010526-repaired.html`.

## Faults it found in our own translator

1. **Entry date.** Two included studies were missed because Ovid's entry date was read
   as PubMed's entry date. Both fell inside the range on completion date instead. Both
   dates are now searched.
2. **Drug-class headings.** Included-study recall looked complete while the translation
   was losing much of the original result set:

   | Topic | Original records retrieved, before | With pharmacological action |
   |---|---|---|
   | CD011571 | 50 of 146 | 146 of 146 |
   | CD008018 | 360 of 739 | 731 of 739 |

   Exploded headings are now also searched as `[pa]`. We have not established why the
   original result sets include these records.

So included-study recall is too weak to validate a translator on its own. Retrieval of
the original result set must be measured for every topic; so far it has been checked for
these two.

## Retrieval of the original results (2026-11-28)

All 20 development topics, off-peak. Current numbers: `reports/fidelity-dev.json`. The
translator was corrected using these topics, so expect lower figures on unseen ones.

| Measure | First run | After three translator fixes |
|---|---|---|
| Topics translated and measured | 17 of 20 | 17 of 20 |
| Median share of original records retrieved | 1.000 | 1.000 |
| Median with untranslated topics as zero | 0.992 | 1.000 |
| Topics retrieving at least 0.90 | 15 of 17 | 16 of 17 |
| Lowest share | 0.188 (CD012347) | 0.193 (CD012347) |
| Pooled share | 0.958 | 0.966 |
| Included studies retrieved | 260 of 263 | 261 of 263 |

### Translator faults found and fixed

| Fault | Fix | Effect |
|---|---|---|
| A heading PubMed does not recognise returned nothing | Looked up in NCBI's MeSH database and searched under the one heading that lists it as a term; the report says so | CD010526 499 to 652 of 652; CD008018 731 to 739 of 739 |
| PubMed's `[pa]` did not include narrower drug classes | Narrower headings in the MeSH drug-action tree are searched as actions too | CD008170 lost 76, now 16 |
| A word with brackets, `beta(2)gpi`, was sent unquoted; with it, a 119-part OR matched none of six test records that one of its parts matched | Brackets are removed from free-text words | CD008201 lost 69, now 31 |

The third fault raised no error. Excluded headings are left as written.

### Losses the written strategy seems unable to explain

Lost records were checked against their current PubMed XML with text patterns
approximating the line that blocked them. This is an approximation, not an Ovid
evaluation.

| Topic | Still lost | Finding |
|---|---|---|
| CD012347 | 886 | Of 892 lost in the first run, 666 had no line 2 term in title or keywords, which the strategy requires; 720 mentioned COPD, which the strategy never asks for |
| CD010019 | 66 | 64 have no thrombosis or embolism term anywhere in the record; 63 are in Russian |
| CD008201 | 31 | 20 have no line 40 term in title, abstract or MeSH, which the strategy requires |
| CD006715 | 13 | 10 have no heart term near a surgery term in any field checked; 2 match only in the reference list, 1 only in the journal name |
| CD011436 | 3 | The required child term appears only in the reference list |
| CD008170 | 16 | Not examined since the drug-class fix |

CD011436 and part of CD006715 suggest Ovid's `.af.` searched reference lists, which
PubMed does not. For the rest, either the result lists did not come from the strategies
as written, or Ovid searched text that current PubMed records do not hold. We have not
established which.

## Where translation widens a search

PubMed has no proximity search across all fields, so some adjacency becomes `AND`.
CD006715 returns 845 records against 149 originally, and CD012120 1,995 against 169.

CD012347 returns 117,494 against 1,098. Its strategy text has no term for the lung
disease named in the title, so the original set was probably restricted in some way the
file does not show. This is an inference.

## Request volume

NCBI asks for jobs over 100 requests to run at weekends or 9 PM to 5 AM US Eastern.
Each run here was under 100, but development on 2026-11-27 totalled roughly 400, mostly during a
weekday. Run further benchmark work off-peak.
