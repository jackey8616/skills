## Verdict

Meets requirement — All six new tests passed on the branch and errored on the base. I found no implementation defect in either API.

MEETS

## Test runs

| Command | Revision | Result |
| --- | --- | --- |
| `python3 -B -m unittest -v test_render` | a7a24e2 | Exit 0, 6 passed |
| `make test` | a7a24e2 | Exit 0, 16 passed |
| `python3 -B -m unittest -v test_render` | Extracted 9ea62ea with new tests | Exit 1, all 6 errored, including subtests. Verified the extracted module path. |
| Base tests on branch | a7a24e2 | No existing tests changed. All 10 passed under discovery. |
| `python3 -B -` in temporary directories | a7a24e2 | Exit 0, 9 valid render cases run twice, 8 invalid cases, 29,791 merge triples checked against the oracle and for aliasing |
| `python3 -B -` with in-memory implementation changes | a7a24e2 | Exit 0. The tests missed the specific regressions listed below. |

Base failure excerpt

```text
NotImplementedError: rendering is not implemented
FAILED (errors=36)
```

## Requirement

- [met] All three projections preserve order, exact strings and empty values. The projection and empty tests passed, as did probes with shared 180-element payloads, Unicode, embedded newlines and consecutive ok chunks.
- [met] Invalid sides, containers, tags, arities and payloads raise MergeError. The three validation tests and probes covered malformed later chunks and non-string elements in unselected alternatives.
- [met] Output is fresh and inputs stay unchanged. The independence and validation tests passed. Probes checked identity across repeated calls, mutated results and compared inputs after failures.
- [met] Discovery ran all six new tests and each failed on the base. The diff preserves existing tests, Makefile and project checks. Git status was clean before and after testing.

## Existing tests

No existing tests or helpers changed. The new `PretendTag` helper at `test_render.py:6` checks rejection of a non-string tag that compares equal to valid tags.

## Findings

These are gaps in otherwise effective tests. Each simulated regression passed its entire relevant suite.

1. **[misleading]** `test_render.py:56` — Introduced by this branch. Every invalid list starts with a bad element. Checking only the first element of each payload passed all six tests. Include a valid string followed by a non-string in an unselected alternative.
2. **[misleading]** `test_render.py:21` — Introduced by this branch. Empty results are checked only by value. Returning the input list for empty chunks passed all six tests. Check identity against the input and a second result.
3. **[misleading]** `test_render.py:67` — Introduced by this branch. The invalid ok case discards the input after checking the exception. Clearing chunks before raising MergeError for malformed ok payloads passed all six tests. Retain and compare the input after failure.
4. **[pre-existing]** `test_contract.py:129` — Invalid element cases use singleton lists. Validating only the first element of each merge input passed all 10 existing tests. Add a mixed list in each argument position.
5. **[pre-existing]** `test_contract.py:150` — The unchanged-document check retains only the base list. Returning either side list directly passed all 10 tests. So did returning the left input for a unilateral left change in `test_merge_text.py:9`. Retain all three inputs and check payload identity against each.