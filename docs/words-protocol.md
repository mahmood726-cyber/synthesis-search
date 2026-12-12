# Do the word suggestions give back a word that was taken out? Protocol, fixed before the code and the run (2026-12-12)

## The suggestions
For each line that stops a listed (not held-back) known study, from the titles, keywords and abstracts of those studies:
- **other forms:** a word sharing its first 5 or more letters (and all but at most 3 letters of the strategy word) with
  a word in that line, which no word in the strategy matches;
- **other words:** a word in the titles or keywords, of 4 or more letters, which no word in the strategy matches and
  which is not on a fixed list of common research words.

At most 8 of each are shown per line, those carried by most studies first. Nothing is added to a search.

## Strategies
The 63 strategies of the [planted-error test](seeded-protocol.md). All have been seen; this is development material.
The rule above was written without running it on any of them.

## Taking a word out
A candidate is a single text word (with or without truncation) searched in a text field, in a line that feeds the final
line and is not excluded by NOT, and removed by deleting it from an OR within its line or, if it is the whole line, by
making that line match nothing. It is not a candidate if another term in the strategy is the same word. Candidates are
tried in a fixed hash order, at most 8; the first whose removal loses an included study the unchanged translation finds
is used.

## Measure and mark
**Given back:** a suggested word on any line is matched by the removed term. Also reported: how many words were shown,
and truncated and untruncated removals separately.

**Mark:** the suggestions stay on the page only if the word is given back in at least 4 of 10 cases with a loss.
Below that they are removed, not adjusted and re-run. A given-back word is one form; it need not recover every study.
