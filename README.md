# Synthesis Search

Search support for the Ahmad Meta-analysis System (AMS): PSX for independently checked screening and extraction; Ahmad Meta for statistical analysis. This is a separate search-assistance tool, not a replacement for the PSX search sign-off or independent human screening.

Called AllSearch until 8 December 2026. The code folder, Python package and dated test records keep that name.

Synthesis Search checks a database search strategy before you rely on it. Paste an **Ovid MEDLINE** strategy, and the PubMed
IDs of studies you already know are relevant. It translates the strategy to PubMed, runs it, and reports which known
studies were missed and why, which lines have faults, and which terms it could not read. It can also search
ClinicalTrials.gov and group the results by trial. It is free: no account, no fee, only open sources. It has no Embase
and does not replace Ovid or a trained searcher.

**Quickest way to use it:** download `app/synthesis-search.html` and open it in Chrome (tested there; other browsers have not
been tried). There is nothing to install. It sends your strategy and PubMed IDs only to NCBI (PubMed), and
to ClinicalTrials.gov if you type registry words. The Python version (`python start.py`, or `start.bat` on Windows)
adds Europe PMC, WHO ICTRP files and other registers, and a fuller record of each run.

**Can you trust it?** Partly, and this project says where it falls short. On 35 Cochrane review topics its
translations found 762 of the 787 included studies (0.968), but it was tuned on those topics, so that is a development
figure and not an unseen test. Two held-back tests fell short; a third passed its own pass mark but not the stricter
scoring contract ([contract-check](docs/contract-check.md)). It has not been tried by real searchers or with a screen
reader. Read the [known faults](docs/known-faults.md) and the [scoreboard](docs/scoreboard.md), and see how it
differs from PubMed Advanced, Polyglot and the Cochrane Library in [features-compared](docs/features-compared.md).
Status: early version; it is not yet reliable for every strategy.

- Direction: [docs/vision.md](docs/vision.md)
- Plan: [docs/plan.md](docs/plan.md)
- First results: [docs/xray-first-results.md](docs/xray-first-results.md)
- Scoreboard, including where it loses: [docs/scoreboard.md](docs/scoreboard.md)
- Faults and limits: [docs/known-faults.md](docs/known-faults.md); the latest reviews (simulated personas, 4-5 December,
  with what was fixed and what was not): [docs/review-2026-12-04.md](docs/review-2026-12-04.md); earlier:
  [review-2026-11-29](docs/review-2026-11-29.md), [review-2026-11-30](docs/review-2026-11-30.md)
- Scored against the scoring contract: [docs/contract-check.md](docs/contract-check.md); a usability test with real searchers has a protocol ready: [docs/usability-protocol.md](docs/usability-protocol.md)
- Ovid's word rules applied on this computer (**development**): [docs/word-rules.md](docs/word-rules.md)
- Third review, 1 December (42 findings, fixed 2 December), and a fourth, six-persona review the same day: [docs/review-2026-12-01.md](docs/review-2026-12-01.md), [docs/review-2026-12-02.md](docs/review-2026-12-02.md)
- What each source holds: [docs/coverage.md](docs/coverage.md), with [checks](docs/coverage-checks.md), [protocol](docs/coverage-protocol.md) and [what is missing](docs/coverage-gaps.md)
- Held-out test of the translator (**fell short**; 2 of its 18 topics turned out to have been seen; re-measured 5 December in [known-faults](docs/known-faults.md)): [docs/heldout-results.md](docs/heldout-results.md)
- Second translator test, on diagnostic-accuracy strategies (**fell short**: translated 24 of 32): [docs/dta-results.md](docs/dta-results.md), [protocol](docs/dta-protocol.md)
- Published cardiology searches, first look: [docs/cardiology-look.md](docs/cardiology-look.md)
- Research review: [docs/research/search-and-screening-2026-11.md](docs/research/search-and-screening-2026-11.md)

## Try it in your browser

Needs [Python](https://www.python.org/downloads/) (written and tested on 3.13; nothing else
to install). Download or clone this folder, then **on Windows double-click `start.bat`**, or
anywhere run:

```
python start.py
```

It opens your browser at http://127.0.0.1:8000/ (or the next free port). The longer form is
`python -m allsearch serve`. Paste a strategy (or load an example), check how each
line is translated, and run it on PubMed. This local page is only reachable from your computer.

**One file, no install: `app/synthesis-search.html`.** Open it in a browser (or put it on any web
host, GitHub Pages included). It is a JavaScript port of the translator, the PubMed client, the
X-ray and the record download, bundled into one 310 KB page with nothing to download or
install: it starts at once, works from a double-click, and makes no request except to PubMed
(NCBI) when you run a search. **Searches PubMed and ClinicalTrials.gov; no other registers, Europe PMC, WHO files or the full receipt yet** (those stay in the local Python version above).

How it is checked: the port must reproduce the Python exactly on recorded cases
(`node js/test_golden.mjs`: 2,598 strategies and 66 texts; `node js/test_golden2.mjs`:
translation pages and 277 replayed PubMed runs with the same requests in the same order and the
same HTML; `node js/test_bundle.mjs`: 3,635 cases through the shipped bundle; counts as of 5 December 2026). The tests run
with the suite when Node is installed. Seen working in Chrome on 3 December 2026, served over http:
the example CD010355 gives 58 records, 6 of 6 known studies found and a 58-record download of the
same size as the Python's. Since 5 December it is also driven from disk (`file://`) in Chrome through
Playwright, with NCBI answered by fake replies, for the line editor, Cancel, Keep, focus and announcements, and the
list of hosts it contacts (`python scripts/network_check.py`). On 5 December the final build, opened from disk in Chrome, was also run once against real NCBI: example CD010355 gave
58 records, 6 of 6 known studies found and no faults (8 requests, all to eutils.ncbi.nlm.nih.gov), the same as on 3 December.
**A person double-clicking it and a real screen reader have not been tested here.** Rebuild with `python scripts/build_html.py`.

To add trials, fill in the ClinicalTrials.gov boxes (the registry cannot read an Ovid
strategy). Results are grouped by trial: a linked paper your PubMed search retrieved, a
linked paper it did not retrieve, no linked paper found, and trials your PubMed results
name that the registry search did not return. A link needs a recorded identifier: the
registry lists the PubMed ID (background references excluded), or the PubMed record
carries the trial number. Link accuracy has not been measured.

The **WHO trial registers** page reads one or several files you export from the WHO
ICTRP portal, joins them and links the trials to PubMed; a **one-button capture** waits
for the file you save on WHO's portal and does the rest ([how, and why WHO is not searched
automatically](docs/who-import.md)). ISRCTN, EU CTIS and the older EU Clinical Trials
Register are searched live with the same boxes, and either list can be saved as a CSV. It was tried on one
real export (ten registers, among them ChiCTR and CTIS); ISRCTN and the older EU register
are tested on invented records only.

Europe PMC takes its own words too. The page compares the first 100 records it returns
with your PubMed search: no PubMed ID, in PubMed but not retrieved, or in both.
`/scoreboard` shows the saved measurements, beginning with the three held-back tests (two fell short; the third passed its own pass mark but not the stricter scoring contract, see [contract-check](docs/contract-check.md); none counts as unseen any more).

A finished run can save every PubMed record in PubMed's own `.nbib` format, which
screening tools commonly accept (import into particular tools has not been tested), or as
a list of PubMed IDs. All records are saved, or none; one search can give at most 10,000.

A three-letter stem such as `boy*`, which PubMed cannot truncate, is searched as `boy`,
`boys` and `boyes` when the strategy would otherwise be refused; inside a phrase such as
`brain dea*`, the phrase is searched exactly. Both are marked "may lose records".

Line numbers may be typed with a strategy, but must run 1, 2, 3 with nothing missing.
Every line must be readable and the last line must join earlier ones. Otherwise the
strategy is refused, because lines refer to each other by number and a split or added line
would combine the wrong ones. Tick "count the records for every line" to compare with
Ovid's line counts. See [testing](docs/testing.md).

## Search X-ray

Give it an Ovid MEDLINE strategy (one line per row) and the PMIDs of studies you already
know are relevant. It translates the strategy to PubMed, runs it, explains each missed
study, flags faults and unrecognised terms, and writes an HTML report.

```
python -m allsearch lint --strategy my-search.txt
python -m allsearch translate --strategy my-search.txt
python -m allsearch xray --strategy my-search.txt --seeds known-pmids.txt --detail
python -m allsearch xray --topic CD010526 --detail
python -m allsearch xray --strategy my-search.txt --seeds known-pmids.txt --hold-back 0.3
python -m allsearch diff first-run.json second-run.json
python -m allsearch export --strategy my-search.txt --out records.nbib
```

**Hold some known studies back.** Use `--holdout test-pmids.txt` or `--hold-back 0.3`.
Only their count is reported, so the search is not shaped to fit them. Each run also
shows a 95% interval and saves a receipt: PubMed build, fingerprints of the strategy and
query, and the result list when it has 10,000 records or fewer. `--line-counts` adds the
count for every line.

`--detail` measures what each part of an OR block contributes; it uses two requests per
part. Runs stop at 100 PubMed requests (`--budget`) and then say the report is
incomplete. Jobs over 100 requests are refused outside weekends and 9 PM-5 AM US
Eastern time, following NCBI policy. Your strategy is sent to NCBI to be run,
and some of its subject headings are looked up in NCBI's MeSH database. No email address is sent.

## What exists

| File | Purpose |
|---|---|
| `allsearch/` | Strategy parser, PubMed translator, fault checks, X-ray, report |
| `data/sources.json` | Access route and rules for 45 sources; the only place these are recorded |
| `scripts/register.py` | Validates the register and renders [docs/source-register.md](docs/source-register.md) |
| `scripts/preflight.py` | Calls each source in `data/probes.json` once and records what answers |
| `reports/` | Dated preflight results |
| `scripts/benchmark.py` | Freezes and scores a development benchmark |
| `scripts/scoreboard.py` | Included studies found by the translated strategy and by title searches on PubMed and Europe PMC (off-peak) |
| `scripts/fidelity.py` | Checks how much of each original result the translation retrieves (off-peak) |
| `scripts/heldout.py` | One-time held-out score under the [protocol](docs/heldout-protocol.md); run on 2026-11-28 |
| `scripts/heldout_dta.py` | Second held-out score, run on 2026-11-29; `scripts/exposure.py` leaves out topics already displayed |
| `data/benchmark/` | Cochrane search strategies with their relevant PMIDs: 20 intervention (development) and the two held-out sets |
| `scripts/coverage.py` | What PubMed and Europe PMC hold of studies that reviews included (needs the SYNERGY+ files, not kept here) |
| `docs/permission-letters.md` | Draft letters to source owners (none sent) |

## Run

Python 3.11 or later. The scripts use the standard library; tests need pytest.

```
python scripts/preflight.py
python -m pytest -q
```

Rebuilding the benchmark needs a local clone of the source repository. It contains
file names that Windows cannot check out, so clone without a checkout:

```
git clone --no-checkout --depth 1 --filter=blob:none https://github.com/CLEF-TAR/tar.git data/external/clef-tar
python scripts/benchmark.py
```

## Limit of the benchmark

In the 20 development intervention topics, all 286 included-study PMIDs (and all 448
screened-in PMIDs) lie inside the original MEDLINE search results; the other benchmark sets
are used the same way. It can test whether our query translation reproduces those
searches. It cannot show what registries or regional databases add; that needs a
purpose-built set.

## Licence

The code in this repository is under the [MIT licence](LICENSE). That covers the software and the text written for it.
It does not change the terms of third-party material: the benchmark data and the sources of the saved search filters
(Cochrane Handbook, SIGN) keep their own terms. Each filter's source, address and retrieval date are recorded in `js/filters.js`; its reuse
terms have not been checked.

## Attribution

Benchmark data derive from [CLEF TAR](https://github.com/CLEF-TAR/tar), MIT licence.
The coverage measurement uses [SYNERGY+](https://github.com/asreview/synergy-dataset), CC0.

<!-- journal-issue1:start -->
## Journal paper(s) from this project

This project has journal paper work in [journal-issue1/](journal-issue1/README.md). Read it before starting new analysis or writing. Nothing is peer reviewed or accepted. Status on 16 December 2026:

- `05-synthesis-search`: REVISED 12 Dec; AI review: minor revision in all three roles; its one new blocking sentence fixed; fresh independent AI review 22 Dec: minor revision (fixes applied, not re-reviewed; AI review is not peer review)

Portfolio target: 40 papers at PMC flagship quality.
<!-- journal-issue1:end -->
