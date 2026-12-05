# The three held-back tests scored against the scoring contract

Made by `scripts/contract_check.py` from the saved protocol reports (`reports/fidelity-*.json`); no request is made. Conditions are those of [scoring-contract.md](scoring-contract.md): 1 translated, 2 at least 99% of the original records still in PubMed retrieved, 3 at most twice as many records as those. A refusal is a failed topic. These topics are no longer unseen, so this is a re-reading of old results, not a new test.

| Test | Topics scored | Translated | Pass 1+2 | Pass all three | Exact 95% interval for all three | With the left-out PubMed-syntax topics as failures |
|---|---|---|---|---|---|---|
| First test (intervention, 28 Nov) | 18 | 10 | 8 | 3 (0.17) | 0.04 to 0.41 | not recorded |
| Second test (diagnostic accuracy, 29 Nov) | 32 | 24 | 23 | 19 (0.59) | 0.41 to 0.76 | 19 of 40 (0.47) |
| Sealed test (diagnostic accuracy, 4 Dec) | 33 | 29 | 29 | 22 (0.67) | 0.48 to 0.82 | 22 of 39 (0.56) |

## Which topics fail which condition

- **First test (intervention, 28 Nov)**: refused 8; below 99%: [('CD000996', 0.883), ('CD006468', 0.137)]; over twice the original records: [('CD007867', 2.5), ('CD010239', 6.2), ('CD011768', 2.6), ('CD012342', 4.2), ('CD012455', 2.8)].
- **Second test (diagnostic accuracy, 29 Nov)**: refused 8; below 99%: [('CD009044', 0.0)]; over twice the original records: [('CD008874', 4.3), ('CD009647', 2.8), ('CD009694', 376.6), ('CD010680', 2.7)].
- **Sealed test (diagnostic accuracy, 4 Dec)**: refused 4; below 99%: none; over twice the original records: [('CD009372', 2.6), ('CD009944', 2.8), ('CD010276', 11.4), ('CD010296', 3.3), ('CD010386', 2.4), ('CD010632', 2.3), ('CD012216', 3.8)].

## Reading this

The contract also asks for a count of topics that pass (the smallest number whose exact one-sided 97.5% lower bound is above the floor 0.70, 34 of 39 for 39 topics) and for no unwarned loss. This table gives the per-topic pass counts so that the reader can apply those rules; it does not re-judge the earlier verdicts.
