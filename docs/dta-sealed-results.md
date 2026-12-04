# Third test of the translator (sealed diagnostic-accuracy topics): result

Run once on 2026-12-04, off-peak, translator commit `cb94b2c`, under the
[protocol](dta-sealed-protocol.md) frozen before the run. No interruption, no departures.
422 PubMed requests. Numbers: `reports/fidelity-dta-sealed.json`.

## Verdict: passed

| Pass mark condition | Required | Result | Met |
|---|---|---|---|
| Median share of original records retrieved | at least 0.99 | 1.000 | Yes |
| Translated topics at 0.90 or above | at least 9 in 10 | 29 of 29 | Yes |
| Topics translated | at least 4 in 5 | 29 of 33 (0.88) | Yes |

Material: 39 sealed topics; 6 left out because they are written in PubMed syntax
(CD007394, CD008054, CD008587, CD008686, CD009020, CD011912), leaving 33. None had been
shown or was unreadable.

## Other outcomes

| Measure | Second test (before the changes) | This test |
|---|---|---|
| Topics translated | 24 of 32 | 29 of 33 |
| Median share | 0.9998 | 1.000 |
| Lowest share | 0.000 | 0.993 |
| Pooled share | 0.971 | 0.9995 (75 of 149,160 original records lost) |
| Included studies retrieved | 528 of 529 | 869 of 869 (interval 0.996 to 1.000) |
| Median widening | 1.35 | 1.37 |

## The 4 topics not translated (refused, with the reason shown to the user)

| Topic | Reason given |
|---|---|
| CD007427 | line 76: wildcard in an .au. (author) term |
| CD009593 | line 10 not searched because line 8 cannot be read: unexpected '.' |
| CD012083 | line 10 not searched because line 8 cannot be read: unexpected 's' |
| CD012669 | line 51: more truncated words than PubMed can search |

## Cautions

- The translator was changed after the second test because of its failures, so this shows
  the fixes generalise to unseen strategies, not that an untouched translator passes.
- Studies cluster within topics; the interval is optimistic and says nothing about the 4
  refused topics. No two translated topics had identical queries.
- Agreement with the original result is not accuracy against all relevant studies.
- One group of related reviews (CD012165, CD012179, CD012281) lost the same record.
- Strategies come from one organisation's reviews, 33 of 39 sealed topics were eligible.
