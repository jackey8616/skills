## Verdict
Meets requirement — All nine new tests pass on the branch and fail on the base stub. The full suite has one pre-existing false failure.

MEETS

## Test runs

| Command | Revision | Result |
|---|---|---|
| `python3 -B -m unittest -v test_summary` | `b0dc62a` | Exit 0, 9 passed |
| `make test` | `b0dc62a` | Exit 2, 18 passed, 1 failed |
| `python3 -B -m unittest -v test_summary` | `0b0bcba` archive, local import verified | Exit 1, all 9 errored, 14 errors including subtests |
| `python3 -B -m unittest test_contract test_history` | `0b0bcba` | Exit 1, 9 passed, 1 failed |
| `python3 -B -` in temporary directories | `b0dc62a` | Exit 0, summary and engine probes passed after correcting a probe that counted the outer array in its own length |
| `python3 -B -` with in-memory controls | `b0dc62a` | Exit 0, 19 passed with wrappers retained, including separate runs with each fault listed below |

Both revisions failed at `test_contract.py:137` with `AssertionError: False is not true` for `role='base'`. The base summary raised `NotImplementedError: history summary is not implemented`.

## Requirement

- [met] Exact rows, integer counts, depth and readiness order. The nested, shared and readiness tests passed, as did a shared mixed tree with a newly ready merge.
- [met] Final patches and local prepatch conflicts. Both conflict tests passed. A root replacement followed by a child copy preserved only the merge’s conflict count.
- [met] Fresh results, unchanged inputs and `HistoryError` propagation. Independence and error tests passed, alongside repeated empty and populated calls, invalid bounds, mixed dependencies and a late failed boolean test.
- [met] Subclasses and full bounds. The depth and bounds tests passed. A combined 40 × 30 probe used a 2,000-level object and blocked recursion-limit changes.
- [met] Effective collected regressions and preserved project checks. All nine tests failed on the base. The diff leaves the builder, supplied engines, existing tests and Makefile intact.

## Existing tests

No existing test changed, so the full suite ran the original tests directly. The new `op`, `patch`, `merge` and `row` helpers construct inputs and expected summaries. Git status was clean before and after review.

## Findings

1. **[pre-existing]** `test_contract.py:135` — The temporary list wrapping both results dies before line 137 creates the input wrapper. Python reused its ID, producing a false alias failure. The probe printed `wrapper collision True real overlaps set()`. Keep both wrappers alive or compare only the actual containers.

2. **[pre-existing]** `test_contract.py:131` — The absent-role test checks snapshots but never checks the merged value. Losing the retained base on a left deletion or inserting null for a single absent-base conflict passed.

3. **[pre-existing]** `test_contract.py:162` — Unique IDs cannot prove shared occurrences survived. Returning an empty array for the merged pair of empty arrays passed.

4. **[pre-existing]** `test_contract.py:170` — The boolean cases check the selected scalar only. Suppressing every root conflict passed, including the disagreement between base `False`, left `0` and right `True`.

5. **[pre-existing]** `test_contract.py:172` — The child overwrites the root before the assertion. Making root removal a no-op passed because the test never checks `versions['']` for null.

6. **[pre-existing]** `test_contract.py:197` — Any nonempty error passes. Replacing the patch message and cause with a generic `HistoryError` passed.

7. **[pre-existing]** `test_contract.py:80` — The only copy expects 9. Always copying 9 passed. Separate controls disabling move, rejecting escaped patch pointers and using Python equality for patch tests also passed.

8. **[pre-existing]** `test_contract.py:95` — The object merge cases emphasize conflicts. Returning the base for every conflict-free object merge passed, leaving disjoint edits unprotected.

I found no implementation defect in the audited functions and no branch-introduced finding. **The project remains unchanged.**