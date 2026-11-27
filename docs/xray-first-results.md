# Search X-ray: first results

2026-11-27, PubMed, 20 development strategies (CLEF TAR 2019, Training, Intervention).
The translator was corrected while looking at these topics, so these figures describe
development data and will be optimistic. The Testing topics have not been read.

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

## Where translation widens a search

PubMed has no proximity search across all fields, so some adjacency becomes `AND`.
CD006715 returns 845 records against 149 originally, and CD012120 1,995 against 169.

CD012347 returns 111,870 against 1,098. Its strategy text has no term for the lung
disease named in the title, so the original set was probably restricted in some way the
file does not show. This is an inference.

## Request volume

NCBI asks for jobs over 100 requests to run at weekends or 9 PM to 5 AM US Eastern.
Each run here was under 100, but development on 2026-11-27 totalled roughly 400, mostly during a
weekday. Run further benchmark work off-peak.
