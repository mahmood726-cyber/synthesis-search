# Searches with more truncated words than PubMed can search: protocol

Written on 16 December 2026, before the tool was changed.

## Already seen
- PubMed's error message: "the number of wildcards (*) exceeds 256". The tool's limit of 250 was judged from one failure.
- A prototype rewriting on the two refused published searches: PMC10463554 went from 286 wildcards to 137 and ran
  (1,903 records); PMC9631864 went from 278 to 276 and stays over the limit. So the outcome for these two is already
  known and is not evidence that the method works elsewhere.

## Change
- The limit becomes PubMed's 256.
- Only where a query is still over the limit after widening, it is rewritten without changing its meaning:
  a repeated part of an OR or AND is written once; `(a AND x) OR (b AND x)` becomes `(a OR b) AND x`;
  inside an OR, a term already covered by a shorter truncated term with the same field tag is left out.

## Pass mark
1. Rewritten and original queries give the same truth value on every one of 2,000 random assignments per case,
   for both published searches and for random trees.
2. No query that was within the old limit changes.
3. PMC10463554 runs on PubMed; PMC9631864 is still refused with a message.
4. All tests pass, in Python and in the page's JavaScript.

Not measured: how many of the review's listed studies PMC10463554 finds is reported, with no mark.
