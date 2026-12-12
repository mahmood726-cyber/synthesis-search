# Translator variants: results (2026-12-05)

Protocol: [variants-protocol.md](variants-protocol.md), committed (70a9aa4) before any request. Code 70a9aa4, measured
on a Saturday (off-peak), both arms in the same run on the same topics. Topics from the development sets and from the two
former held-out sets (intervention and diagnostic-accuracy), all already looked at, so this is **not an unseen test**. Reports: `reports/variants-tw.json` (581 requests) and `reports/variants-fields.json` (116 requests).

## Variant `tw`: `.tw.` as `[tw]` instead of `[tiab]` (18 topics whose query changes)
| | current | variant |
|---|---|---|
| Original records retrieved (sum) | 78,342 | 78,357 (+15) |
| Included studies found (sum) | 680 | 680 |
| Topics that lose anything | none | none |
| Median records returned, variant / current | | 1.08 (individual topics up to 1.62: CD011768 24,192 to 39,232) |

**Rule result: adopt (all conditions met), as written in the protocol before measuring.** I am not changing that result.
My recommendation is **not** to adopt it, and this is judgement added afterwards, not the rule:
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
one topic, so the idea has value. Why records are lost was not established at this point: the `union` variant below
added the original-title field and recovered nothing, so the loss comes from something else the all-fields search
reaches (heading words, substance names or other term fields).

## Limits
Few topics (18 and 3), all development material; the three `fields` topics are too few to say how often the loss
occurs. Nothing here changes what AllSearch searches.

## Variant `union`: `.tw,ot.` and similar as `[tiab]` OR `[ot]` (same 3 topics; code 89f5b65, 116 requests)
| | current | variant |
|---|---|---|
| Original records retrieved (sum) | 14,309 | 14,275 (-34) |
| Included studies found (sum) | 29 | 29 |
| Topics that lose original records | | CD010558 (-33), CD010173 (-1) |
| Largest single-topic records ratio | | 0.61 (CD010173: 136,063 to 83,035) |

**Rule result: not adopted**, with the same two topics losing the same records as `fields`. Adding `[ot]` recovered
one record in the whole run (CD010173's records went from 83,034 to 83,035) and no original record. So the loss does
not come from the original-title field. It must come from what `[all]` reaches and these two fields do not: heading
words and substance names (`hw`, `nm`, which this variant drops), and for `tw` the other term fields. That is a
reading of the numbers, not a measured cause; the cause was not isolated.

## Care with these three results
Three variants were tried on the same three topics (`fields`, `union`) and on eighteen (`tw`). Trying several ideas on
few topics invites picking whatever happens to pass. No variant is adopted, so nothing was picked; a fourth variant
tuned on these same topics would need fresh topics to mean anything. The current translator (`[all]` for these
combinations) stays, because it loses nothing and is wider than Ovid, which the notes now say.

## Addendum (2026-12-10): `.nm.`, `.ot.` and `.hw.` mapped to their own PubMed fields: no test material
The 4 Dec review proposed `.nm.` as `[nm]`, `.ot.` as `[ot]` and `.hw.` as `[mh:noexp]`/`[sh]` instead of `[all]`.
Counted in the 70 development topics (the same three files as above; the sealed set not read), by the fields of each
searched line: `.nm.` on its own: 0 lines; `.ot.` only inside a combination (`ot+tw`, 143 lines, 1 topic); `.hw.`:
4 lines in 1 topic (3 alone, 1 with `kf`). A single-field `nm` or `ot` variant changed 0 of 70 topics (dry run).
So no measurement of these three mappings is possible on what exists, and none is claimed. Nothing in the translator
changed. They need topics whose strategies use these fields, which means unseen strategies that do; until then they
stay as noted in the page (the `[all]` search is wider than Ovid's, and the note says so).

`scripts/variants.py` now also reports the largest single-topic records ratio (`max_record_ratio`) in every verdict,
since the median alone hid CD011768's 1.62 under `tw`. The adoption rule itself is unchanged.

