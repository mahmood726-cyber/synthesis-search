# Trial registers through a WHO ICTRP export

2026-12-01. `allsearch/ictrp.py`; page `/who` on the local search page.

WHO ICTRP gathers trial registers, among them ChiCTR, ISRCTN, ANZCTR, IRCT, CTRI, jRCT,
the EU registers and ClinicalTrials.gov. No free automatic route to it was found, so a
person exports a file and AllSearch reads it. Nothing is collected from WHO or any
register by the program.

## Use

1. `python -m allsearch serve`, then open the **WHO trial registers** page.
2. Search the [ICTRP portal](https://trialsearch.who.int/) with a few words.
3. Press *Export results to XML*, read WHO's terms, *I agree* if you accept them, then
   *Export all trials to XML*.
4. Reload the page. It lists `ICTRP-Results*.xml` in your Downloads folder.

## What is shown

Records by register: number and link, title, status, registration date, target size, the
date WHO processed the record, whether results are posted, and PubMed papers carrying the
trial number as a secondary source ID. Contact names, e-mail addresses, telephone numbers
and addresses are never read. An export older than 7 days is flagged.

## Terms, as read on the portal

Name the source as WHO ICTRP, keep the data current, show the date WHO processed them, no
marketing or commercial use, no use of WHO's name or emblem in association with the data,
no claim of ownership. WHO gives no warranty.

## Checked once

One real export (*dapagliflozin AND atrial fibrillation*): 30 records from 10 registers,
5 of them ChiCTR. The portal had said "31 records for 30 trials", so **one record shown on
the portal was not a record in the file**. 2 of the 30 had a PubMed paper carrying their
number. The lookup form was tested on one number each from ten registers that PubMed does
hold, and found it. This does not measure how many published trials go unlinked.

## Limits

- Not a live search, and not your Ovid strategy: the portal's own search decides what is
  in the file.
- A paper that does not carry the trial number is not linked. Numbers written differently
  in PubMed are missed; only the hyphenated old ChiCTR form is also tried. Whether PubMed
  writes CTIS numbers as the page sends them is untested.
- The record limit of an export is not known.
- The merged list cannot be downloaded from the page.

## One list with a search

On the search page, choose the export under **WHO trial export**. The run then shows one
list of trials from the export and, if its boxes are filled, the ClinicalTrials.gov
search, grouped by whether your PubMed search retrieved a linked paper.

Records are one trial only on recorded register numbers: the same number, or one record
listing another's. EU numbers match with or without the `CTIS`, `EU CT` or `EUCTR`
prefix and the country or version ending. Titles, sizes and sponsors are never used, so a
trial registered twice without a cross-reference is listed twice. A listed number can
belong to a parent or follow-on study, so each joined row says why. ClinicalTrials.gov's
own secondary numbers are not read from its search, only from its records in a WHO file.
An earlier version of the importer missed one real link because one record wrote
`CTIS2024-513719-28-00` and the other `2024-513719-28-00`.

## Dropping a file, and the receipt

On the WHO page and on the search form, a file box takes an export dragged onto it or
chosen with a click. The file is read in memory, not saved; the last three are held until
the page is stopped, so *Change this search* keeps the choice. The page uses no scripts:
the box is the browser's own file box. **Dragging was not tried with a real mouse**, only
choosing a file with the same box, in a test browser.

Every run (and the WHO page) offers a **receipt**: a JSON file with the exact PubMed query
and its database build, what was sent to ClinicalTrials.gov and its data time, the WHO
file's name, size and SHA-256, the trial list with why records were joined and why each
paper is linked, and the time. The page shows the receipt's own SHA-256. No local path or
contact detail is in it.

**What a receipt does not show.** A fingerprint shows a file has not changed since this
program read it. It does not show the file is genuine, that the search was good, or that
no other search or file was left out. It is not signed, and anyone can write one. Cite it
as a record of what was done, not as proof that nothing was omitted.
