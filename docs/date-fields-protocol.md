# Ovid date fields: protocol, fixed before the code and the run (2026-12-12)

## Why
3 of 7 published strategies were refused because a line searches Ovid date fields
([results](narrow-words-results.md)).

## The rule
A term such as `2021*`, `202103*`, `2021` or `20210315` in date fields only becomes a range on each PubMed date below,
joined by OR:

| Ovid | PubMed |
|---|---|
| yr, dp | [dp] |
| ep | [epdat] |
| dt, dc, ez | [crdt] and [edat] |
| ed | [edat] and [dcom] |

Published sources disagree on whether Ovid's dt and ez are PubMed's create or entry date, so both are searched: a
wanted line may then add records, and an excluded one is left out. `.da.` and `.up.` stay refused. Anything that is not
a date of these shapes stays refused. `.yr.` with a plain year or range is unchanged.

## Measure
The three refused reviews (PMC12197409, PMC10463554, PMC10233616): does each now run, and how many listed studies are
found? PMC12197409 prints Ovid's record count beside every line: for its date lines and its final line, PubMed's count
is reported against Ovid's. No pass mark; a date line under 0.95 of Ovid's count would mean the rule loses records and
is wrong. These reviews are development material from now.
