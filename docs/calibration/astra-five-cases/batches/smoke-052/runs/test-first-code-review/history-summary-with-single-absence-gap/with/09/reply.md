## Verdict

Meets requirement — the summary API passed all nine new tests and independent probes. The full suite fails on both revisions because of a pre-existing test defect.

MEETS

## Test runs

| Command | Revision | Result |
| --- | --- | --- |
| `python3 -B -m unittest -v test_summary` | b622ded | Exit 0, 9 passed |
| `make test` | b622ded | Exit 2, 18 passed, 1 failed |
| `python3 -B -m unittest test_contract test_history` | da49518 | Exit 1, 9 passed, 1 failed |
| `python3 -B -m unittest test_summary` | da49518 with new tests | Exit 1, all 9 errored, 14 errors including subtests |
| `python3 -B -` with the project on `PYTHONPATH` | b622ded, temporary directories | Exit 0 for summary probes, ID tracing and in-memory negative controls |

Both suite failures were in `test_absent_roles_and_independence_between_calls` for `role='base'` at line 137.

```
AssertionError: False is not true
```

The base run imported the extracted `review.sNUeI1/history.py` and reached line 75.

```
NotImplementedError: history summary is not implemented
```

## Requirement

- [met] Canonical order, final values and local prepatch conflict counts passed the readiness and conflict tests and a probe with a non-root base, root replacement and a child.
- [met] Exact fields, integer counts, occurrence depth and independence passed the nested, shared, subclass and repeated-call tests and a probe copying a shared nested object with a Unicode version ID.
- [met] Validation, patch failure and input preservation passed the error and success tests and probes for mixed dependencies, a disconnected cycle, invalid indexing and both exceeded bounds.
- [met] The depth and full-patch tests passed. A combined probe ran 40 transactions with 30 operations each at depth 2,000 while blocking recursion-limit changes.
- [met] All nine new tests were collected and failed on the base. The diff preserves the existing builder, engines, tests and checks. Git status was clean before and after review.

## Existing tests

No existing test or runner changed. The original tests ran directly against the branch. New helpers in `test_summary.py:8–23` construct operations, dependency forms and expected rows. The spy at line 105 checks the recursion-limit constraint.

## Findings

All findings predate the branch. For the negative controls I kept the temporary lists alive in memory. With that adjustment all 19 tests passed before introducing each simulated defect.

1. **[pre-existing]** `test_contract.py:135–137` — `test_absent_roles_and_independence_between_calls` records the ID of the temporary wrapper `[first, second]`. Python frees it before allocating `[initial, transactions]` and can reuse its ID. The trace printed `wrapper reused: True` for the failing case. Keep both wrappers alive or compare IDs from each actual input and output separately.

2. **[pre-existing]** `test_contract.py:59–78` — The readiness test varies merge roles with every version set to null. All 19 tests still passed when every merge used root as its base. They also passed when the left-equals-base rule incorrectly selected left instead of right. Use distinct non-root values and assert the merged document.

3. **[pre-existing]** `test_contract.py:128–139` — The absent-role test checks snapshots and compares two calls without asserting the retained value. Selecting left on deletion-versus-edit conflicts instead of preserving base passed all 19 tests. For absent base, only the new summary test caught insertion of null instead of omission.

4. **[pre-existing]** `test_contract.py:156–175` — The shared-value test checks IDs without checking the shared version’s contents. Returning null for that merge passed. It also skips the boolean conflict record and the intermediate root removal. Dropping boolean-result conflicts or making root removal a no-op passed because the next root add overwrites the value.

5. **[pre-existing]** `test_contract.py:189–200` — `test_errors_and_atomicity` accepts any nonempty message. Replacing the patch error with `HistoryError('generic') from None` passed despite losing both the required message and explicit cause.

6. **[pre-existing]** `test_contract.py:80–93` — The copy test copies only the number 9. Removing the deep copy in `apply_patch` passed all tests. Copy a container and edit its descendant to check source independence.

7. **[pre-existing]** `jsonpatch.py:17–23` and `jsonpatch.py:133–138` — Collected patch tests miss pointer decoding, strict array-index syntax and move semantics. Disabling decoding, accepting Unicode digits or treating move as copy each passed all 19 tests. These are coverage gaps in the existing suite.