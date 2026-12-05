# Scoring rules for the next test

Drafted and agreed by the owner on 2026-11-30: floor 0.70, the per-topic thresholds and
the gate of 63 of 70. No sealed topic has been opened to write it. **Not yet frozen**: no
scoring script exists, no translator commit is fixed and nothing is registered outside
this repository.

**Status added 2026-12-05.** The sealed test was then run on 2026-12-04 under
[dta-sealed-protocol.md](dta-sealed-protocol.md), whose pass mark is the second test's, not this contract's, and
without the gate below being met (40 of 70 seen strategies passed when measured on 2026-11-30). The repository holds no
record of a decision to waive the gate. Scored against this contract's own conditions afterwards,
the sealed test does not pass: see [contract-check.md](contract-check.md).

## What it tests

Whether AllSearch turns an Ovid MEDLINE strategy it was not built on into a PubMed search
that keeps almost everything the original found, without returning far more.

## Material

The 39 sealed diagnostic-accuracy topics of CLEF TAR 2019, under steps 1 to 5 of
[dta-protocol.md](dta-protocol.md). New here: strategies that are identical once spacing
and capitals are ignored count once, the first by topic ID. The script applies this before
scoring, without displaying anything.

This material can be used once. Fresh published strategies would be stronger, but they
come without the original result set: scoring them needs someone with Ovid access to
export results, used only to check.

## A topic passes only if all three hold

| | Condition |
|---|---|
| 1 | The strategy, as published and unedited, is translated |
| 2 | At least 99% of the original records still in PubMed are retrieved |
| 3 | Up to the estimated search date, it returns at most twice as many records as those |

A refusal is a failed topic. A topic is left out only if the data make a condition
impossible to compute (no original record still in PubMed, or no entry date to estimate
the search date); each is listed. A network or limit failure is fixed and resumed, never
counted or left out.

## Pass mark: both conditions

**A. Enough topics pass.** The smallest number for which the exact one-sided 97.5% lower
bound of the pass rate is above the floor. Choose the floor:

| Floor | Needed if 39 topics | Chance of passing if the true rate is 0.95 | 0.90 | 0.85 |
|---|---|---|---|---|
| **0.70 (agreed)** | 34 | 0.99 | 0.81 | 0.46 |
| 0.80 | 37 | 0.69 | 0.24 | 0.05 |

If topics are left out, the same rule is applied to the number that remain.

**B. No unwarned loss.** No topic retrieves under 99% of the original records without a
"may lose records" warning on the translation. With none in 39, the rate is below about
7.4% (one-sided 95%); it does not show that there are none.

## When the sealed topics may be opened

Only after at least **63 of the 70** strategies already seen pass the three conditions,
with no unwarned loss. Today's saved measurements (translator `26745ab`):

| Seen strategies | Pass all three | Under 99% with no "may lose records" warning |
|---|---|---|
| 20 development | 10 | 3 |
| 18 from the first test | 8 | 2 |
| 32 from the second test | 22 | 0 |
| **All 70** | **40** | **5** |

At 40 of 70 the sealed test would almost certainly fail, and the material would be spent.
The warning column was worked out with the present translator, whose queries for those
topics are identical to the measured ones. Later fixes let at least one refused strategy
translate; it is not counted here.

## Frozen and registered before the run

- Translator commit; commits of every scoring script and the measuring code; this file.
- A dated copy registered outside this repository (for example on OSF), by the owner.
- Saved for each topic: query, MeSH answers, PubMed build, counts, the original records
  retrieved and lost, and the full result list when it has 10,000 records or fewer.
- A script that recomputes every figure from the saved files without the network.
- One scored run, off-peak. Later runs are labelled development.

## Reported whatever the result

Every topic's three values and warnings; the median share and widening; each refusal and
its reason; included studies retrieved, with an exact interval. A shortfall is reported as
a shortfall.

## Limits

- Diagnostic-accuracy reviews from one organisation and period only.
- The collection is public, so the AI that wrote the translator may have seen it in
  training; a check of saved sessions cannot detect that.
- The origin of the collection's result lists has not been verified.
- Agreement with an old search is not recall of all relevant studies.
- No other tool is compared. Comparing is a separate step in the
  [plan](review-2026-11-30.md).
- The thresholds (99%, twice) were chosen after seeing results on other strategies.

## Agreed 2026-11-30

Floor 0.70, so the "0.80" row above is not used. At least 99% retrieved and at most twice
the records. Gate of 63 of 70. Registration outside the repository, proposed on OSF with
the owner's own account, is still to be done before any run.
