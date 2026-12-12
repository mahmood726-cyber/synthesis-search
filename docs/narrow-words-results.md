# Narrower word suggestions: results

[Protocol](narrow-words-protocol.md), fixed before the code, the fetch and the run. Run on 12 December 2026. Data:
`reports/narrow-words.json`, `reports/words-measure-narrow.json`.

## Mark not met: the box is removed
The narrow rule showed **no words** on the new reviews. Fewer than 10 words was set in advance as failure.

## Reviews
The query gave 69 hits. Most were protocols, several used PubMed rather than Ovid, and 7 had an Ovid MEDLINE strategy
and at least 5 included-study IDs, not counting one seen before.

| Review | Known studies found | Stopped on a topic line | Old rule words | New rule words |
|---|---|---|---|---|
| PMC12640750 (HPV vaccination) | 137 of 142 | 0 | 0 | 0 |
| PMC11005084 (Wolbachia, dengue) | 6 of 7 | 0 | 0 | 0 |
| PMC10486188 (platinum, breast cancer) | 32 of 38 | 3 | 8 | 0 |
| PMC8406580 (HIV point-of-care tests) | 11 of 12 | 1 | 4 | 0 |
| PMC12197409, PMC10463554, PMC10233616 | not searched: refused | | | |

So the test is thin: 4 missed studies were stopped on a topic line, in 2 reviews. It shows that the narrow rule
rarely has anything to say, not how good its words would be if it did.

## What narrowing gives up
The [planted-word test](words-protocol.md), repeated on its old strategies: a removed word was given back in **2 of
15** cases (0 of 7 truncated, 2 of 8 not), against 10 of 15 for the old rule. The median list shown was empty.

## A larger fault found on the way
**3 of these 7 strategies were refused** because a line limits by Ovid date fields the tool cannot read
(`.yr,dp,dt,ep,ez.`, `.dt.`, `.dc,dp,ed,ep,yr.`). With the one refusal in the [first set](published-results.md), 4 of
14 published searches could not be run.

## Code
Removed after this run: the word box, `words.py`, `words.js` and the scripts that measured them. To run them again,
check out the commit named in each report. Trial filters still get no heading suggestions.
