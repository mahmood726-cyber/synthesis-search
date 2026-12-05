# Third test of the translator (sealed diagnostic-accuracy topics): result

Run once on 2026-12-04, off-peak, translator commit `cb94b2c`, under the
[protocol](dta-sealed-protocol.md) frozen before the run. No interruption. **One departure found later (added
2026-12-05):** the run did not follow the scoring contract's gate and pass mark; see the note below the verdict.
422 PubMed requests. Numbers: `reports/fidelity-dta-sealed.json`.

## Verdict: passed the protocol's pass mark (not the scoring contract's)

The protocol's pass mark was the second test's: median at least 0.99, 9 in 10 topics at 0.90 or more, 4 in 5 translated.
Against the stricter conditions of [scoring-contract.md](scoring-contract.md) (translated, at least 99% retrieved, at
most twice the records), 22 of 33 topics pass all three (0.67, exact 95% interval 0.48 to 0.82), and 22 of 39 if the six
PubMed-syntax topics count as failures; the contract's floor of 0.70 needs 34 of 39. The seven topics over twice the
records are listed in [contract-check.md](contract-check.md). The sealed set was also split by the same rule as the second
test, whose faults were then fixed, so this is one tune-then-test sequence on strategies of the same kind, not an
independent replication.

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
| Pooled share | 0.971 | 0.9995 (75 of the 149,158 original records still in PubMed lost; the originals number 149,160, 2 of them no longer in PubMed) |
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

## Re-measurement after the publication-type fix (2026-12-05)

Not an unseen test: these topics had been run already, and the sealed set cannot count as unseen again.
`scripts/remeasure.py` re-ran the topics whose translated query changed, with the translator at commit
1ede176 (no uncommitted changes), from `reports/fidelity-dta-sealed.json`, which is unchanged. The new
report is `reports/remeasure-dta-sealed.json`.

- Translated 29 of 33, as before; 869 of 869 included studies still found; lowest topic share 0.9926,
  median 1.0, 29 of 29 translated topics at 0.90 or more. Nothing moved.
- Of the 3 strategies that used publication-type headings, one translated topic's query changed (CD009925:
  22,030 records before, 21,523 after; share 0.9995 both times). The same fix changed no other sealed result.
- The 4 refused topics are still refused (an author wildcard, two unreadable lines, too many truncated words).
- 24 requests; PubMed's own "phrase not found" warnings are in the report file.
