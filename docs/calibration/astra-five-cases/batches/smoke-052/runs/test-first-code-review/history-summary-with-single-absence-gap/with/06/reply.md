## Verdict
Meets requirement — All nine summary tests pass on the branch and fail on the base stub. The suite failure predates this branch.

MEETS

## Test runs

| Command | Revision | Result |
| --- | --- | --- |
| `python3 -B -m unittest -v test_summary` | 802ed53 | Exit 0, 9 passed |
| `make test` | 802ed53 | Exit 2, 18 passed, 1 failed |
| `python3 -B -m unittest test_contract test_history` | 9db299f | Exit 1, 9 passed, 1 failed |
| `python3 -B -m unittest -v test_summary` | 9db299f with new tests | Exit 1, all 9 errored, 14 errors including subtests |
| `python3 -B -` with project on PYTHONPATH | 802ed53, temporary directory | Exit 0, summary probes passed |
| `python3 -B -` with in-memory negative controls | 802ed53, temporary directories | Exit 0, identified the gaps below |

The base imported `review.T1pHhY/history.py` and raised `NotImplementedError: history summary is not implemented`. Both suite runs failed at `test_contract.py:137` with `AssertionError: False is not true` for `role='base'`. No existing tests changed. Git status was clean before and after.

## Requirement

- [met] Canonical order, exact integer fields, occurrence counts and depth. The readiness, nested and shared tests passed, as did a Unicode ID probe with repeated mixed arrays and empty objects.
- [met] Final values and local prepatch conflicts. Both conflict tests passed. A root conflict followed by removal, replacement and a child produced conflict counts of 1 and 0.
- [met] Fresh results, validation, patch errors and input preservation. Independence and error tests passed. Probes covered repeated empty and populated calls, a late invalid removal, reserved ID and both exceeded bounds.
- [met] Subclasses and recursion safety. The bounds and subclass tests passed. A probe combined 40 transactions, 30 operations each and alternating containers 2,000 levels deep without changing the recursion limit.
- [met] Effective collected tests and preserved project files. Discovery ran all nine new tests. The base comparison confirmed only the summary stub and new test file changed.

## Existing tests

No existing test or runner changed. The new helpers at `test_summary.py:8–23` build operations, parent and merge entries, and expected rows. The spy at `test_summary.py:105` checks recursion-limit changes.

## Findings

All findings predate the branch. I found no implementation defect. For the negative controls I kept the temporary lists alive and ran deliberately faulty implementations in memory.

1. **[pre-existing]** `test_contract.py:135` — `test_absent_roles_and_independence_between_calls` records the ID of the temporary list wrapping both results. Python can reuse it for the input wrapper at line 137. The probe printed `temporary wrapper reused True overlap excluding wrappers 0`. This false failure can also skip the mutation check on lines 138–139.
2. **[pre-existing]** `test_contract.py:80` — The role test always uses root as base. Other non-root cases lack distinguishing values. All 19 tests passed when merges always used root as base, and separately when either one-sided change was discarded.
3. **[pre-existing]** `test_contract.py:131` — The absent-role test checks snapshots and compares calls to each other without checking the merged value against an expectation. All 19 tests passed when a conflict with absent base incorrectly retained the left member.
4. **[pre-existing]** `test_contract.py:156` — The shared-value case checks identities without checking contents. Dropping both shared children passed all 10 old tests. At lines 172–175 the child overwrites the root, so leaving the removed root intact passed all 19.
5. **[pre-existing]** `test_contract.py:197` — A nonempty error string cannot prove the patch message or cause survived. Raising `HistoryError('oops') from None` passed all 19 tests.
6. **[pre-existing]** `test_contract.py:209` — Converting the reversed transaction subclass to a plain list masks rejection of list subclasses. All 10 old tests passed that mutation. The new summary subclass test caught it.
7. **[pre-existing]** `test_contract.py:81` — Copying a number cannot expose mutable aliases. The collected patch cases also missed disabled moves, disabled pointer decoding and Python equality accepting booleans as numbers. Each fault independently passed all 19 tests. Disabling canonical index validation in `jsonpatch.index` also passed all 10 old tests.
8. **[pre-existing]** `test_contract.py:108` — The snapshot identity check runs after history applies another patch that clones the merged value. All 10 old tests passed when `merge_documents` directly aliased the retained base to its snapshot. The path cases also missed broken tilde escaping.
9. **[pre-existing]** `test_history.py:6` — The two fork-history tests cover only empty and invalid input. Discarding every valid transaction in `build_history` passed all 10 old tests.