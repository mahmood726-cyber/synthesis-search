# Do the heading suggestions give back a heading that was taken out? Protocol, fixed before measuring (2026-12-08)

The [heading suggestions](known-faults.md) for missed studies are unmeasured.

## Strategies
The 63 translatable strategies of the [planted-error test](seeded-protocol.md). The sealed set is not read. The
suggestion rule was written without measuring on them; one of them (CD012347) was looked at on screen afterwards.

## Taking a heading out
In each strategy, headings that feed the final line, are not excluded by NOT, and whose name appears only once in the
strategy are tried in a fixed hash order. A heading is taken out by deleting it from an OR within its line, or, if it
is the whole line, by making that line match nothing. The first one whose removal loses at least one included study
that the unchanged translation finds is used. At most 8 are tried per strategy; a strategy with none is counted and
left out.

## Measure
The changed strategy is run as a searcher would run it, giving the included studies the unchanged one found.
- **Given back:** the removed heading's name is among the suggestions for any line (at most 8 are shown per line).
- Its position in that list, and how many headings were shown altogether.

Reported separately for headings that were exploded and not: a missed record often carries a narrower heading than an
exploded one, so the exact name is then less likely to appear. A narrower or related heading that would also recover
the study is **not** credited, so this undercounts usefulness; the number shown says how much a searcher must read.

## Limits
Removing a heading is one kind of gap, and the easiest kind for this rule. No pass mark: a first measurement. Any
change to the rule after reading the result makes these strategies development material for it.
