# Trial registers through a WHO ICTRP export

2026-12-01, revised the same day after [a review](review-2026-12-01.md). `allsearch/ictrp.py`
and `allsearch/merge.py`; page `/who` on the local search page.

WHO ICTRP gathers trial registers, among them ChiCTR, ISRCTN, ANZCTR, IRCT, CTRI, jRCT,
the EU registers and ClinicalTrials.gov. No free automatic route to it was found, so a
person exports a file and Synthesis Search reads it. Synthesis Search never contacts WHO's portal. It
does search four other registers live (below), at the moment you ask, storing nothing.

## Guided capture (one Start button; the clicks on WHO's site are yours)

Open **WHO trial registers** and press **one-button capture** (`/who/capture`). Type the
words you will search for on the portal (optional). Synthesis Search shows the three steps, opens
the portal in a new tab when you click its link, and then **waits**: this page checks your
Downloads folder every few seconds, and as soon as a new `ICTRP-Results*.xml` is saved
after you pressed Start, it reads it, joins it with files from earlier searches, looks for
PubMed papers, and shows the list, the downloads and the receipt. *Add another WHO search*
repeats it and combines. Your part is the portal itself: the search, *Export results to
XML*, WHO's terms and *Export all trials to XML*. Tried in a real browser with a file
saved while the page waited.

## Why a file, and not a live search of WHO

WHO's portal has `robots.txt` "User-agent: * / Disallow: /": every automated agent is told
to stay out, with no exception for a tool acting for a user. So Synthesis Search does not
automate the portal. WHO's sanctioned programmatic route is the **ICTRP Web Service**
(JSON, real time), "available to the public for research purposes only", with conditions
and cost on request. A request for it is drafted in
[who-web-service-request.md](who-web-service-request.md) and **not sent**. If WHO grants
access, a connector can be added; until then a person exports the file.

## Use

1. `python -m allsearch serve`, then open the **WHO trial registers** page.
2. Search the [ICTRP portal](https://trialsearch.who.int/) with a few words.
3. Press *Export results to XML* (not CSV), read WHO's terms, *I agree* if you accept them,
   then *Export all trials to XML*.
4. Reload the page. It lists `ICTRP-Results*.xml` in your Downloads folder, with the time
   each was saved. Tick one or **several**; files with other names, or in other folders, can
   be dragged onto the file box, several at once. Repeat steps 2 and 3 for each search the
   review needs.

The page says which folder and name pattern it looks for.

## Several files, downloads and the portal words

Several exports are combined into one list. A record held by two files (same register and
number) is kept once, the one WHO processed later, and the repeats are counted. The age
warning uses the oldest file. Records of different files join on recorded numbers like any
others.

Each list offers a **CSV** (opens in a spreadsheet; cells that begin with a character a
spreadsheet would run are defused) and a text file of the **PubMed IDs of linked papers**,
as links in the page. A file over 1.5 MB is not linked and the page says so.

Two optional boxes take **what you searched for on the WHO portal and the date**. They go
in the receipt as you typed them, marked as not checked: Synthesis Search cannot see what the
portal was asked.

## Free routes to four of the same registers (no export needed)

WHO's own web service costs money and its portal bars automation, so Synthesis Search also reaches
the primary registers directly, with the same boxes as the ClinicalTrials.gov search, each
one live and storing nothing:

| Register | Route | Notes |
|---|---|---|
| ClinicalTrials.gov | documented public API | built first |
| ISRCTN | documented public API ("intended for third parties") | one request at a time, limit 200 |
| EU CTIS | the public search its website calls; **not documented by EMA** | may change; checked on every reply; condition and intervention boxes map to its own fields |
| EU Clinical Trials Register (older EudraCT trials) | the public search **page** its website serves; no API exists | layout checked on every reply; up to 100 trials; its terms ask for the name and the access date, both shown |

Not reachable this way: ChiCTR, CTRI, jRCT and most others have no public interface that
Synthesis Search can use (a verification code was reported on ChiCTR's own search by an earlier check that is not
saved here, so treat this as unverified; the project does not answer such codes), so they come through the WHO export. In a real test export
(*sacubitril AND valsartan*, 335 trials from 15 registers) ClinicalTrials.gov held 138,
ChiCTR 66, JPRN 44, CTRI 24, the EU register 22, IRCT 12, CTIS 9 and ISRCTN 1. The four
live routes (ClinicalTrials.gov, ISRCTN, CTIS, the EU register) cover 170 of those 335
records; the other **165 (49%)** come from registers with no live route and need the
export. The live routes are not a replacement for WHO's portal.

## What is shown and kept

Records by register: number and link, title, status, registration date, target size, the
date WHO processed the record, whether results are posted, and PubMed papers carrying the
trial number as a secondary source ID. The whole file is read to parse it, but only those
fields are kept: contact names, e-mail addresses, telephone numbers and addresses are **not
kept, shown or saved**. A file dropped on the page is read at once, and only what was read
(not the file) is held in memory, the last three, until the page is stopped. An export
older than 7 days, or dated in the future, is flagged.

A record without a trial number or register name is left out and counted; characters not
allowed in XML are removed and counted. Both are shown on the page. A CSV export is
refused with a message to use the XML export.

## Terms, as read on the portal

Name the source as WHO ICTRP, keep the data current, show the date WHO processed them, no
marketing or commercial use, no use of WHO's name or emblem in association with the data,
no claim of ownership. WHO gives no warranty. Every record shown carries WHO's processing
date and the name "WHO ICTRP". The terms say nothing about each register's own terms for
records that arrive inside an export; which governs is not settled (see the register).

## Checked once

One real export (*dapagliflozin AND atrial fibrillation*): 30 records from 10 registers,
5 of them ChiCTR, one CTIS. ISRCTN and the older EU register were **not in it** and are
tested on invented records only. The portal had said "31 records for 30 trials"; the file
held 30 records, which join into 29 distinct trials. 3 records carry WHO's own "other
records" flag; only one such pair is in the file. 2 of the 30 had a PubMed paper carrying
their number. The lookup form was tested on one number from each of ten registers that
PubMed does hold, and found it. This does not measure how many published trials go
unlinked.

## How records are joined

Records are one trial only on recorded register numbers: the same number, or one record
listing another's *whole* number among its other IDs. A number inside other words
("Extension of NCT01111111") is not a number. A known prefix (`CTIS`, `EU CT`, `EUCTR`,
`EudraCT`, `JPRN-`), spaces and trailing bracketed text are allowed. EU numbers match with
or without a country ending; a CTIS ending (`-00`, `-01`) tells different CTIS numbers
apart, and a missing ending matches any. Titles, sizes and sponsors are never used.

A trial is registered once in a register, so two different numbers of one register are
**never joined**, however they are linked: master protocols, extensions and follow-on
studies stay separate and are shown as "related, not joined". A trial registered twice
without a cross-reference is listed twice. Every record of a joined trial is listed with
its own number, register, status and dates, and a withdrawn copy is marked.
ClinicalTrials.gov's own secondary numbers are read from a WHO file only, not from its
search.

An earlier version missed one real link (`CTIS2024-513719-28-00` against
`2024-513719-28-00`), and could join unrelated trials through a shared master protocol or
a number found inside a sentence.

## One list with a search

On the search page, choose the export under **WHO trial export**, or drop a file. The run
shows one list of trials from the export and, if its boxes are filled, the
ClinicalTrials.gov search, grouped by whether your PubMed search retrieved a linked paper.
It is **not a systematic search of all registers**: the WHO portal's own search chose the
file's records, and your boxes the ClinicalTrials.gov part, not your PubMed strategy. A
trial in the first group may simply be off-topic.

## The receipt

Every run (and the WHO page) offers a **receipt**: a JSON file with the exact PubMed query
and its database build, what was sent to ClinicalTrials.gov and its data time (or why it
failed), the WHO file's name, size and SHA-256, the trial list with why records were joined
and why each paper is linked, what was not searched, and the time. The page shows the
receipt's own SHA-256. No local path or contact detail is in it. A list too large for a
browser link (over 1.5 MB) is left out of the file, and the file says so.

**What a receipt does not show.** A fingerprint shows a file has not changed since this
program read it. It does not show the file is genuine, that the search was good, or that
no other search or file was left out. It is not signed, and anyone can write one. Cite it
as a record of what was done, not as proof that nothing was omitted.

## Dropping a file

A file box on the WHO page and on the search form takes an export dragged onto it or
chosen with a click. The page uses no scripts: the box is the browser's own file box.
**Dragging was not tried with a real mouse**, only choosing a file with the same box, in a
test browser. A file is checked before it is kept, and one large file is read at a time.

## Limits

- Not a live search, and not your Ovid strategy: the portal's own search decides what is
  in the file. The record limit of an export is not known; a made-up export of 20,000
  records was read and combined in about 5 seconds, which says nothing about WHO's limit.
- The older EU Clinical Trials Register and CTIS are searched live, not read from their
  downloads. Both depend on pages or endpoints their owners do not promise; a change stops
  the search with a message.
- A paper that does not carry the trial number is not linked. Numbers written differently
  in PubMed are missed; only the hyphenated old ChiCTR form is also tried. Whether PubMed
  writes CTIS numbers as the page sends them is untested. A number that cannot be
  searched is named on the page, not shown as "not found".
- The portal writes its export date as month/day/year (1 December 2026 reads
  `12/01/2026`, as seen). The page assumes this; a day-first date would be misread.
- Numbers in forms not listed above (a space inside a number other than NCT and ISRCTN,
  other prose) are kept as written and may not join.
- The merged list can be saved from the page as a CSV (with the last rows saying what was
  sent to each register and how much was left out) and as a list of PubMed IDs; the receipt
  lists every trial.
