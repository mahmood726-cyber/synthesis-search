# "X not (X limited to …)" and "not any date": protocol, fixed before the code and the run (2026-12-12)

## Why
A published strategy's `54 not 55`, where 55 is 54 limited to English, keeps 25,332 of 29,579 records
([results](date-fields-results.md)). Another is refused on `119 not (1$ or 2$).ed.`.

## The rules
1. `A not (A and B)` is `A not B`: the same records by logic. It is applied when the line kept is one of the conditions
   of the excluded line, directly or through `limit` and `and` lines. B is still translated narrowly, so nothing Ovid
   keeps can be removed that was not removed before for that reason.
2. In an excluded position only, `1$` or `2$` in date fields means "has a date". The exclusion is left out, which can
   only add records. Anywhere else it stays refused.

## Measure
- PMC10233616: line 56 should equal the records of line 54 that PubMed does not mark English (`54 not english[la]`), within
  1%. Known studies found by the whole search, before and after, are reported; they may fall where the earlier result
  came from the fault.
- PMC10463554: does it run, and how many of its listed studies are found?

No pass mark beyond the first line. Both reviews are development material.
