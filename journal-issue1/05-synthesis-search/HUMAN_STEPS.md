# Items that need a person, or that existing data cannot fix

## For the owner
1. Say why the scoring contract was not applied to test 3, and whether it was waived.
2. Confirm authors, order, affiliations, ORCID, correspondence, contributions, funding, interests, ethics wording and the AI statement (all marked OWNER TO CONFIRM).
3. Tag a release and archive it (for example on Zenodo) for a DOI. Update the README counts and size.
4. Arrange an independent handling editor (the author is an editor of the journal) and outside peer review, including an information specialist.
5. Decide whether the holdings measurement belongs in this paper at all. The referee would drop it.
6. The local source repository is four commits ahead of the public one (word suggestions). Decide whether to push them; the paper does not describe them.
7. Keep the software-test logs and live-example outputs in the repository; the paper's figures for them rest on CHECKS.md only.
8. Re-run `code/verify_references.py` when online requests are allowed, and replace `reference_check.txt`.
9. Check the reuse terms of the bundled search filters and that the journal accepts the screenshots. Open `manuscript.docx` in Word; no JATS has been made.

## Fundamental limits (new work needed)
- The third test fails the standard agreed for it, and the sealed topics are spent.
- No unseen test of the described version, and nothing registered outside the repository. A new test needs new strategies with original results exported by someone with Ovid access.
- No searcher has used the tool: a usability study is needed.
- No comparison with Medline Transpose, Polyglot or searchrefiner.
- One developer, tester and writer, with an AI assistant; one benchmark from one organisation.
- PubMed only; no Embase or CENTRAL.
- Judge the 17 warnings on unchanged strategies and test the current checker on unused strategies.
