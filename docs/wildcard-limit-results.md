# Searches with more truncated words than PubMed can search: results

[Protocol](wildcard-limit-protocol.md), written before the tool was changed. Run on 16 December 2026. Data:
`reports/wildcard-limit.json`. 1,126 tests pass, 2 skipped; the JavaScript checks match.

| | PMC10463554 | PMC9631864 |
|---|---|---|
| Wildcards before | 286 | 278 |
| Wildcards after rewriting | 138 | 276 |
| Same truth value on 2,000 random assignments | yes | yes |
| Python and JavaScript give the same text | yes | yes |
| Runs on PubMed | **yes**, 1,903 records | no: still refused |

The mark is met. PubMed's limit is 256 wildcards, as its error message states.

PMC10463554 finds 34 of its 126 listed studies (all 126 are in PubMed). The strategy limits records to 2015-2022
dates (lines 120-123), and the review lists older studies too, so this is not a recall figure. How many of the 92
are missed for that reason was not measured.

PMC9631864 has few repeats to remove. Of the four published searches once refused, three now run.

## Combining saved searches does not get round the limit

Tried on 16 December 2026 before building anything: two searches of 150 wildcards each were saved on PubMed's
history server, then combined by number. PubMed refused the combination with the same message. Running the
halves separately and merging record numbers inside the tool is possible but was not built: it would change the
counts, explanations, links and downloads for one known published search. The refusal now says how many
wildcards the search needs and suggests splitting it.
