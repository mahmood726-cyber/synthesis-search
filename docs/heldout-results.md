# Held-out test of the translator: result

Run once on 2026-11-28, off-peak, with translator commit `774990a`, under the
[protocol](heldout-protocol.md). No interruption. 111 PubMed requests.
Numbers: `reports/fidelity-heldout.json`.

**Correction, 2026-11-29:** two of the 18 topics had been displayed before the translator
was written, so only 16 were unseen. The verdict is the same without them
([below](#correction-two-topics-had-been-seen)).

## Verdict: fell short

| Pass mark condition | Required | Result | Met |
|---|---|---|---|
| Median share of original records retrieved | at least 0.99 | 1.000 | Yes |
| Translated topics at 0.90 or above | at least 9 in 10 | 8 of 10 | No |
| Topics translated | at least 4 in 5 | 10 of 18 (0.56) | No |

Of 20 Testing topics, two also occur in the development set and were excluded
(CD011571, CD012164), leaving 18.

## Other outcomes

| Measure | Held-out | Development (tuned on) |
|---|---|---|
| Topics translated | 10 of 18 | 17 of 20 |
| Median share | 1.000 | 1.000 |
| Median with untranslated topics as zero | 0.510 | 1.000 |
| Lowest share | 0.137 | 0.193 |
| Pooled share | 0.841 | 0.966 |
| Median widening | 1.87 | 1.54 |
| Included studies retrieved, translated topics | 145 of 146 | 261 of 263 |

The interval for 145 of 146 is 0.962 to 1.000. Studies cluster within topics, so it is
optimistic, and it says nothing about the eight untranslated topics.

## By topic

| Topic | Share | Original records lost | Included found |
|---|---|---|---|
| CD001261 | 1.000 | 0 of 571 | 22 of 22 |
| CD004414 | 1.000 | 0 of 336 | 7 of 7 |
| CD007867 | 1.000 | 0 of 943 | 9 of 9 |
| CD009642 | 1.000 | 0 of 1,922 | 50 of 50 |
| CD010239 | 1.000 | 0 of 224 | 10 of 10 |
| CD012342 | 1.000 | 0 of 2,353 | none listed |
| CD011768 | 0.9998 | 2 of 9,160 | 25 of 25 |
| CD012455 | 0.999 | 1 of 1,593 | 5 of 5 |
| CD000996 | 0.883 | 33 of 281 | 6 of 6 |
| CD006468 | 0.137 | 3,344 of 3,874 | 11 of 12 |

| Not translated | Reason |
|---|---|
| CD009069 | Fewer than four letters before a wildcard (`HPV*`) |
| CD010038 | The same (`boy*`) |
| CD010753 | The same (`TCA*`) |
| CD011140 | The same (`IMT*`) |
| CD011977 | The same (`IOL$`) |
| CD012069 | The same (`boy*`) |
| CD012551 | The same (`CPP*`) |
| CD010558 | Wildcard inside a word (`double-blind*`) |

## Looked at after scoring

These observations were made after the result was fixed. Any change they lead to is
development work, and these 18 topics can no longer serve as an unseen test.

- **Short stems.** PubMed needs four characters before `*`. Seven topics failed on this.
  It cost little in development, where it did not predict how often it would be fatal.
- **CD006468, two silent faults.** Line 17 was sent to PubMed as
  `("clinical trial"[pt] OR random:[tiab] OR tu.xs.[all])`. Ovid's `:` truncation and
  its exploded subheading `tu.xs.` were passed through as text. Neither raised an error,
  and the lost records traced to a line fail line 17.
- **CD000996.** The lost records traced to a line fail line 13, the corticosteroid line.
  Not examined further.

## Fixed afterwards (development, not a new score)

On 2026-11-28 the translator was changed to read `:` as truncation and `.xs.` as a
subheading, and to refuse field labels and symbols it does not know. Measured again,
CD006468 retrieved 3,795 of 3,874 original records (0.980) and 12 of 12 included studies;
see `reports/fidelity-testing-after.json`. The scored result above is unchanged.

Later the same day, three-letter stems were spelled out (marked "may lose records"),
and a further silent fault was fixed: authors' notes such as `[Block A AND Block B]`
had been searched as words. On these topics, now development material, 17 of 18
translate, the median share is 0.9997, 16 of 17 reach 0.90 and 491 of 491 included
studies are found. **This is not a pass:** the translator was changed after seeing them.
Only a new unseen set can show whether it now meets the mark.

## Correction: two topics had been seen

On 2026-11-27, 40 minutes before the translator was first committed, the whole search
strategies of CD000996 and CD001261 were displayed in the working session. This was
found on 2026-11-29 by searching the saved sessions. The recalculation below was made
after the results were known.

| Measure | As run, 18 topics | Without the two, 16 topics |
|---|---|---|
| Translated | 10 of 18 | 8 of 16 |
| Translated topics at 0.90 or above | 8 of 10 | 7 of 8 |
| Median share | 1.000 | 1.000 |
| Median with untranslated topics as zero | 0.510 | 0.068 |
| Lowest share | 0.137 | 0.137 |
| Pooled share | 0.841 | 0.836 |
| Median widening | 1.87 | 2.55 |
| Included studies retrieved | 145 of 146 | 117 of 118 (0.954 to 1.000) |

It fell short on the same two conditions either way.

## What this shows

Where the translator handled a strategy's syntax, it usually reproduced the original
result closely. It does not yet handle enough of Ovid's syntax to be relied on for an
unseen strategy, and it can fail without saying so.
