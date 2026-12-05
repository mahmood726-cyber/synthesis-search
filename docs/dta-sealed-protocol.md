# Third test of the translator: the sealed diagnostic-accuracy topics

Drafted and frozen 2026-12-04, before any sealed topic was opened.

## Question

Since the second test (see [dta-results.md](dta-results.md)) the translator was changed
(`.pt.` publication types, keyword fields, limit lines, clearer refusals). Does it now meet
the pass mark on strategies that were neither built on nor scored?

## Material

The 39 topics set aside as sealed by `scripts/heldout_dta.py` (same hash, same salt, same
CLEF TAR 2019 commit). `scripts/heldout_sealed.py` takes that script's steps unchanged,
with the two halves swapped: intervention topics, topics shown in a saved working session,
unreadable files and strategies written in PubMed syntax are left out and listed. Frozen
set: `data/benchmark/clef2019-dta-sealed.json`. In that file the key `scored_half` holds the
sealed topics and `sealed_half` the ones scored in the second test.

## Freeze

| Item | Value |
|---|---|
| Translator commit | `cb94b2c` |
| Pass mark agreed | 2026-12-04 |
| Date run | 2026-12-04; passed, see [dta-sealed-results.md](dta-sealed-results.md) |

## Outcomes and pass mark

Same as the second test: median share of original records retrieved at least 0.99, at
least 9 in 10 translated topics at 0.90 or above, at least 4 in 5 eligible topics
translated. Also reported: pooled share, median with untranslated topics as zero, included
studies retrieved, widening, and the result with repeated strategies counted once.

## Rules

1. One scored run. The script refuses a second once one has finished.
2. Network or request-limit stops are fixed, recorded under Departures, and resumed.
3. No sealed topic file is opened or shown by hand before the run.
4. The run is made off-peak under NCBI policy.
5. Falling short is reported as falling short.

## Limits

- Strategies come from one organisation's reviews; some repeat each other.
- The translator was changed after the second test in response to its failures, so this
  tests whether those fixes generalise, not an untouched translator.
- Agreement with the original result is not accuracy against all relevant studies.
- PubMed today differs from MEDLINE on Ovid at the time of the search.

## Departures

None were recorded at the time.

**Added 2026-12-05, after the run:** this protocol used the second test's pass mark (median at least 0.99, 9 in 10
topics at 0.90, 4 in 5 translated). It did not apply [scoring-contract.md](scoring-contract.md), agreed 2026-11-30,
which opens the sealed set only after 63 of 70 seen strategies pass (40 of 70 did) and uses a floor of 0.70 with
per-topic conditions of at least 99% retrieved and at most twice the records. The repository holds no record of a
decision to waive that gate. Scored afterwards against the contract's conditions, 22 of 33 sealed topics pass all
three (see [contract-check.md](contract-check.md)).
