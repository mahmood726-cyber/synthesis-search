# Translator variants: protocol, fixed before measuring (2026-12-05)

Two review findings would change what is searched. This protocol fixes the test and the rule first.
`scripts/variants.py` applies a variant inside the measuring process only; the shipped translator is not changed
by it.

## Variants
- **tw**: Ovid `.tw.` (and lines whose fields include `tw` and end up as title/abstract) searched as PubMed `[tw]`
  instead of `[tiab]`. Reason: Ovid's text word also covers heading words and other term fields.
- **fields**: a combination such as `.tw,ot.` or `.ti,ab,hw.` searched as `[tiab]` instead of the all-fields `[all]`
  it gets now. Reason: `[all]` also covers author, affiliation and journal, far wider than Ovid. This is the
  narrower direction: it may lose records the original kept, so it is only adopted if it loses none.

## Topics
Only topics whose translated query actually changes under the variant, from the development intervention set, the
former intervention held-out set and the former DTA held-out set (these are development material now). The sealed
DTA set is not read. Both arms are measured in the same run, on the same day, with the same original result sets.

## Measures (per topic, as in `allsearch/fidelity.py`)
Original records retrieved, included studies found, records returned.

## Rule (fixed now)
Adopt a variant only if, over the changed topics: no topic retrieves fewer original records or finds fewer included
studies than the current translator; the totals are not lower; and the median ratio of records returned (variant
over current) is at most 1.10. Otherwise it is not adopted, and the result is published as measured. A variant that
narrows the search and loses nothing is a gain; a variant that loses any original record is not adopted, however
small the loss.

## Limits
Development topics were used to tune the translator before, so a pass is not an unseen result. A pass is a reason to
adopt the variant and then test it on whatever unseen topics exist later. Topics are few (the dry run lists them);
the interval on a small count is wide, and the rule is deliberately strict about any loss.

Run off-peak (weekend or 9 PM to 5 AM US Eastern): `python scripts/variants.py --variant tw --wait`, then
`--variant fields`. Results: `reports/variants-<variant>.json`.

## Added before measuring: variant `union` (2026-12-05, after the first two results)
Follows from the `fields` result: `.tw,ot.` and similar combinations searched as `[tiab]` OR `[ot]` (original title
and keyword fields), so the one field `[tiab]` missed is searched too. Heading-word (`hw`) and substance-name (`nm`)
fields are not searched in this variant; that is a known narrowing and the measurement shows whether it matters.
Same topics rule, same rule for adoption (no topic loses anything; totals not lower; median ratio at most 1.10).
Because the rule capped only the median, **the largest single-topic ratio is also reported** and judged by hand; a
pass on the rule alone is not a recommendation. The `tw` and `fields` results are already recorded and unchanged.
