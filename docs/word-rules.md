# Ovid's word rules applied on this computer

2026-11-30, revised 2026-12-01 after [a review](review-2026-12-01.md). Development.
`allsearch/refine.py`, measured by `scripts/refine_measure.py`. **Not part of the search
page or the export**, and measured on 13 strategies only.

## The problem

PubMed cannot search word stems near one another, so the translator searches
`(blood adj3 clot*)` as `blood AND clot*`, and similar lines the same way. Many seen
strategies fail the [scoring rules](scoring-contract.md) by returning far too much.

## The method

1. Run the translated search on PubMed, up to the date wanted.
2. Download those records (free).
3. Ask PubMed which of them match each condition this computer does not judge: subject
   headings, publication types and the like.
4. Apply Ovid's adjacency, phrase, truncation and field rules to each record's title,
   abstract, original title, keywords, headings and substance names.
5. Remove a record only when the whole strategy cannot be true of it. Anything unknown
   keeps the record. Exclusions are left to PubMed.

**Spellings.** Both the record's text and the search word are read as written and without
an apostrophe, hyphen or inner full stop, and with a Greek letter as its name. So
`crohn's` finds "Crohns", `(u.s.)` finds "US", `covid-19` finds "COVID19".

**Which absences count.** A record is removed for a missing word only where the field
searched is known: `.ti.` and `.ab.`, and `.mp.` for a word without a digit (registry
numbers are also searched by `.mp.`; a truncation limit such as `exercise*1` is not a
digit in this sense). For `.tw.`, `.kf.`, `.ot.`, `.kw.` and the rest, the fields Ovid
searches were **not checked**, so a missing word proves nothing and the record is kept.
`--assume tw,kf,...` on the measuring script treats those labels as certain, as an
explicit assumption, and writes `reports/refine-assumed.json`.

## Measured

13 strategies (`reports/refine.json`; the assumption run in `reports/refine-assumed.json`).
Development: all had been seen. Four were chosen as small ones that return too much; nine
more are the smallest others, as far as a limit of 100 requests reached.

| | Before | After, default | After, assuming `.tw.`, `.kf.`, `.ot.`, `.kw.` |
|---|---|---|---|
| Records, all 13 together | 8,433 | 4,353 | 4,072 |
| Strategies within both [scoring limits](scoring-contract.md) | 7 | 10 | 10 |
| Original records removed, of 3,213 retrieved | | 0 | 0 |

| Strategy | Records before | After, default | After, assuming | Times the original, before and assuming |
|---|---|---|---|---|
| CD010526 | 1,612 | 682 | 682 | 2.47 to 1.05 |
| CD012120 | 1,869 | 175 | 175 | 11.06 to 1.04 |
| CD007867 | 2,339 | 1,016 | 1,016 | 2.48 to 1.08 |
| CD011977 | 411 | 411 | 201 | 2.11 to 1.03 |
| CD009694 | 304 | 178 | 178 | 1.89 to 1.11 |
| CD012164 | 90 | 88 | 61 | 1.64 to 1.11 |
| CD010355 | 52 | 52 | 43 | 1.21 to 1.00 |
| CD006715 | 805 | 805 | 805 | 5.40 to 5.40 |

The other five changed little. Three strategies move from failing to passing both limits
in either mode. CD011977 is narrow enough only if `.tw.` and `.kf.` are trusted, and still
fails because PubMed's search had already lost records. CD006715 searches "all fields"
(`.af.`), which is not judged here. The rules cannot recover lost records.

The default keeps about 280 more records than the assumption: that is the price of not
knowing what `.tw.` and `.kf.` search. Whether the assumption is right is not known; it
removed no original record on these strategies (0 of 3,213), which is some evidence and no
proof.

## How much to trust this

- Mostly small strategies, all seen, used for development.
- **Each of three runs on new material found a way to lose an original record**, and the
  rules were changed after seeing it: "group's" did not match `groups` (CD007867), "C.T.A."
  did not match `CTA` (CD009694), and a review found the search word was not read in the
  spellings a record was (`crohn's` against "Crohns"). So 0 removed is not a test, and other
  differences between PubMed's or Ovid's word reading and this one should be expected.
- A removed record is a lost record. The rules can only be trusted after they have been
  run on every seen strategy, and then on unseen ones.
- PubMed lists at most 10,000 records for one search, so larger results are not covered.
- It needs every candidate record downloaded: about one request per 200 records.
- The agreed scoring rules speak of the translated search. Counting results after these
  rules changes what is scored, and needs the owner's agreement before any test.
- The cached records are kept only for the same query, search date and lost originals; a
  change to any of them makes the program fetch again.
- The word matching was made about ten times faster on 1 December (positions of each word
  are indexed). On seven strategies the old and new versions gave identical results.
