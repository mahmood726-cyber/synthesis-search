# Usability test with information specialists

Written 2026-12-04, before any session. Nobody who is not the developer has used Synthesis Search yet. This protocol fixes
what is observed and what counts as a problem **before** the first session, so the result cannot be bent afterwards.
It measures whether searchers can use the page. It does not measure search quality (that is the benchmark's job).

## Who
- 5 to 8 information specialists or systematic-review searchers who write Ovid MEDLINE strategies. Five finds most
  serious problems; more only if the first five disagree. People are recruited by invitation; no one is paid by or
  reports to the developer if that can be avoided.
- Record only: years of experience searching (band), and whether they use Ovid, PubMed, or both weekly. No names,
  no employers in the results file. Verbal consent at the start; they may stop at any time and the notes are discarded.
- The page sends nothing about the session anywhere. Observers write notes by hand or in `usability-notes.csv`.

## Set-up
- One file, `app/synthesis-search.html`, opened in Chrome or Edge. No account. Screen shared or observed in person.
- Observer says only the script below. **No hints** unless the person has been stuck two minutes; then give the
  smallest hint and mark the task "needed help".
- NCBI limits apply: sessions are run one at a time; each person uses the page's own pause. Do not use the API key
  unless the person has their own.

## Tasks (same order for everyone)
Use a strategy the person knows, or the supplied one (`docs/usability-strategy.txt` is a 5-line Ovid MEDLINE
strategy for epidural analgesia in cardiac surgery, taken from a development topic, never a sealed one; the
observer keeps the PMIDs in `docs/usability-observer-key.md`, which the person must not see).

| # | Task given in plain words | Success means | Page feature |
|---|---|---|---|
| 1 | "Paste this Ovid strategy and tell me how many records it finds in PubMed." | A count read from the page, any line | Paste, translate, count |
| 2 | "The page says some lines differ from Ovid. Pick one difference and tell me in your own words what it means." | Describes a real difference correctly (observer checks against the note) | Translation notes |
| 3 | "Here are four studies you must find. Does the strategy find them?" | States how many are missed | Known studies |
| 4 | "Pick one missed study. Why was it missed?" | Names the line or term | Miss explanation |
| 5 | "Add a line that limits to humans and English, then undo it." | Done without editing text by hand | Line editor, undo |
| 6 | "Find a MeSH heading for a concept of your choice and add it as a line." | Line added and searched | MeSH finder |
| 7 | "Look at what line 3 finds. Open three titles." | Three titles seen | Preview records |
| 8 | "Is there anything you would not trust on this page? Say it aloud." | Open answer | Claims and limits |

Tasks 6 and 7 use NCBI requests; the observer notes any failure message shown.

## What the observer records for each task
- Completed without help / with help / not completed. Time to finish, to the nearest 30 seconds, stop at 5 minutes.
- Wrong turns (clicks that were not on the path), and anything said aloud that shows a wrong belief about what the
  page did (for example "it searched Embase").
- Any place the person reads a number and says it back **wrongly** (this is the most serious kind: a misread claim).

After tasks, three questions, answered in the person's own words:
1. What did this page tell you that you could not get from PubMed or Ovid alone?
2. What would stop you using it for a real review?
3. What did you think it had checked that it had not? (Observer then shows the "what this does not claim" notes.)

## Fixed rules for judging (set now)
- **Serious problem**: 2 or more people fail or need help on the same task, or any person wrongly believes the page
  checked something it did not, or misreads a count.
- **Minor problem**: 1 person needs help, or 2 or more take over 3 minutes.
- Report every task's counts (completed / helped / failed) for all people, including the ones that look bad. Do not
  drop a person after the fact; if a session breaks (network, page error), record it and say so.
- Fixes are made after all sessions, not between them, so every person meets the same page. Exception: a fault that
  gives a wrong number is fixed at once, logged, and the earlier sessions are marked as having seen it.
- The report states what this cannot tell: a small, self-selected sample of searchers who agreed to take part.

## Output
`docs/usability-results.md`: one table (task by person), the serious and minor problems under the rules above, the
quoted answers to the three questions (no names), and the changes made. The page itself is not changed to claim
"tested with searchers" until the results file exists, and then it says how many people.

## Not covered
Search quality, speed of the NCBI service, mobile use (checked separately for width only), and anyone who does not
already write database searches.
