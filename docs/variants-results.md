# Translator variants: results (2026-12-05)

Protocol: [variants-protocol.md](variants-protocol.md), committed (70a9aa4) before any request. Code 70a9aa4, measured
on a Saturday (off-peak), both arms in the same run on the same topics. Development topics only, so this is **not an
unseen test**. Reports: `reports/variants-tw.json` (581 requests) and `reports/variants-fields.json` (116 requests).

## Variant `tw`: `.tw.` as `[tw]` instead of `[tiab]` (18 topics whose query changes)
| | current | variant |
|---|---|---|
| Original records retrieved (sum) | 78,342 | 78,357 (+15) |
| Included studies found (sum) | 680 | 680 |
| Topics that lose anything | none | none |
| Median records returned, variant / current | | 1.08 (individual topics up to 1.62: CD011768 24,192 to 39,232) |

**Rule result: adopt (all conditions met).** My recommendation is **not** to adopt it, and this is judgement, not the rule:
the protocol expected `[tw]` might narrow the search, and it widens it. The gain is 15 of 78,342 original records (0.02%)
and no included study, for a median 8% more records to screen and up to 62% more on single topics. The rule capped only
the median, which hides the topics that widen most. The shipped translator is unchanged. If you want it, it is a
one-line change plus new goldens.

## Variant `fields`: combinations such as `.tw,ot.` or `.ti,ab,hw.` as `[tiab]` instead of `[all]` (3 topics)
| | current | variant |
|---|---|---|
| Original records retrieved (sum) | 14,309 | 14,275 (-34) |
| Included studies found (sum) | 29 | 29 |
| Topics that lose original records | | CD010558 (2,815 to 2,782, -33), CD010173 (5,495 to 5,494, -1) |
| Median records returned, variant / current | | 0.98 (CD010173: 136,063 to 83,034, -39%) |

**Rule result: not adopted.** Two topics lose original records, so the fixed rule rejects it. Records fall sharply on
one topic, so the idea has value; it loses records because Ovid's `ot` and `hw` fields are real fields that `[tiab]`
does not cover. A later variant could search `[tiab]` OR `[ot]` and be measured the same way; it has not been tried.

## Limits
Few topics (18 and 3), all development material; the three `fields` topics are too few to say how often the loss
occurs. Nothing here changes what AllSearch searches.
