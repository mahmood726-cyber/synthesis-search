# Ovid date fields: results

[Protocol](date-fields-protocol.md), fixed before the code and the run. Run on 12 December 2026. Data:
`reports/date-fields.json`.

## Two of the three refused reviews now run
| Review | Now | Known studies found | PubMed records |
|---|---|---|---|
| PMC12197409 (postnatal depression) | runs | 2 of 6 | 249 |
| PMC10233616 (diabetes care) | runs | 294 of 548 | 26,566 |
| PMC10463554 (epilepsy in pregnancy) | still refused: `line 121: cannot read entry date '1$'` | | |

Line 121 is `119 not (1$ or 2$).ed.`, an Ovid way of keeping records with no entry date yet. The protocol does not
read `1$` as a date.

## Against Ovid's own counts (PMC12197409)
| Line | Ovid | PubMed |
|---|---|---|
| 9, `(2021* or 2022*).yr,dp,dt,ep,ez.` | 2,128,800 | 3,526,141 |
| 8 and 9 | 36 | 56 |
| Final | 36 | 249 |

The date line is not under Ovid's count. PubMed is larger on every line, including those with no date (line 1: 582 against
252), and has records added since that search. The final line is much larger mainly because line 11,
`yr="2021 -Current"`, now runs to today.

The four studies not found there: two trials from 2017 and 2018, outside the 2021 limit of this update search, and two
correction notices.

## PMC10233616 is not a fair count
Its studies not found are older than the update the strategy searches. But its records are inflated by an older
fault: line 56 is `54 not 55`, where 55 is line 54 limited to English. Ovid keeps the few non-English records; the
tool keeps 25,332 of 29,579, because it narrows everything after NOT so as never to lose a record. 82 of the 294
studies found are older than 2013 and reach the result this way. The date line lets none of them through.

These three reviews are now development material. 1,115 tests pass, 2 skipped.
