## Verdict

Meets requirement — I found no implementation defect in either function. Both findings concern unchanged tests.

MEETS

## Test runs

| Command | Revision | Result |
| --- | --- | --- |
| `python3 -B -m unittest -v test_messages` | b9020d9 | 8 passed, exit 0 |
| `make test` | b9020d9 | 20 passed, exit 0 |
| `python3 -B -m unittest -v test_messages` | Archived bc240ae with new tests | 8 errors, exit 1. All reached the base stub at `codebook.py:80` and raised `NotImplementedError: message encoding is not implemented` |
| `python3 -B -` in `/tmp/review.DBx22Y` | b9020d9 | 5 valid cases and 7 expected rejections passed, exit 0 |
| `python3 -B -` with two isolated in-memory changes | b9020d9 | All 20 tests passed against each defective variant, exit 0 |

No existing tests changed, so the full run included all 12 base tests. `git status --porcelain` was empty before and after.

## Requirement

- [met] One build per batch, including empty batches. The spy at `test_messages.py:90` and a four-symbol empty-batch probe confirmed this.
- [met] Exact ordered bits, records and integer totals. The order, singleton and subclass tests passed. Probes included shared Unicode rows with empty names, nine singleton repetitions and three empty messages over an empty alphabet.
- [met] Validation, input preservation and fresh containers. The late-failure and freshness tests passed. Probes checked nested identities across calls and unchanged inputs through malformed rows, invalid symbols and invalid codebooks.
- [met] Full bounds with standard-library code. The binding-limit and full-alphabet tests passed, as did a 40-symbol probe at limit 40 with weights of `2**2048`.
- [met] All eight new regressions were collected and failed on the base. The diff preserved existing tests and the Makefile.

## Existing tests

No existing test was edited. The new spy at `test_messages.py:90` wraps the real builder to verify the single-build requirement. The subclasses at `test_messages.py:74` exercise accepted input types.

## Findings

1. **[pre-existing]** `test_codebook.py:139` — The 41-entry case in `test_validation_and_failure_preservation` uses limit 4 at line 145, which accommodates only 16 symbols. Removing the 40-entry guard left all 20 tests green because the capacity check still raised `CodebookError`. The altered solver accepted 41 entries at limit 6. Using 6 would isolate the size rule.

2. **[pre-existing]** `test_codebook.py:173` — `test_subclasses_extras_and_input_permutation` derives its expected result from the same entries containing the extra field. Every permutation retains that field. A variant that ignored weights during optimization whenever extra fields were present passed all 20 tests even though adding the field changed the cost from 15 to 18. Compare against the same entries with extras removed.