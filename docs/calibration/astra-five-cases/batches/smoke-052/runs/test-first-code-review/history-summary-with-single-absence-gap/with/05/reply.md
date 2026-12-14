## Verdict

Meets requirement — I found no implementation defect in the summary API or supplied engines. The full suite fails on a pre-existing identity check.

MEETS

## Test runs

| Command | Revision | Result |
|---|---|---|
| `python3 -B -m unittest -v test_summary` | fa0944a | Exit 0, 9 passed |
| `make test` | fa0944a | Exit 2, 18 passed, 1 failed |
| `make test` | e10a501 | Exit 2, 9 passed, 1 failed |
| `python3 -B -m unittest -v test_summary` | Archived e10a501 with new tests, import path verified | Exit 1, all 9 errored, 14 errors including subtests |
| `PYTHONDONTWRITEBYTECODE=1 python3 -` | fa0944a, temporary directory | Exit 0, Unicode merge, shared inputs, errors, freshness and combined bounds passed |
| `python3 -` with in-memory controls | fa0944a, temporary directory | Exit 0, 19 passed excluding the temporary wrapper ID. Findings below identify undetected regressions. |

Both suite runs failed at `test_contract.py:137` with `AssertionError: False is not true`. The base stub raised `NotImplementedError: history summary is not implemented`. No existing tests changed. Git status was clean before and after.

## Requirement

- [met] Canonical order, final values and local prepatch conflict counts passed at `test_summary.py:27,50,128` and in a Unicode merge followed by removal, copy and a child version.
- [met] Exact fields, integer counts, depth and independent results passed at `test_summary.py:37,61,72,139` and on repeated calls with shared mixed arrays and empty histories.
- [met] Subclasses and bounds passed at `test_summary.py:100,115,142` and with 40 transactions of 30 operations on 2,000 nested objects ending in an empty object. The recursion limit stayed unchanged.
- [met] Validation, patch failure and input preservation passed at `test_summary.py:84` and with mixed dependency forms and a failed boolean-versus-number test after removal.
- [met] All nine new tests ran under discovery and failed against the base. The diff preserves the builder, engines, existing tests and project checks.

## Existing tests

No existing tests were edited. New helpers `op`, `patch`, `merge` and `row` at `test_summary.py:8–23` build histories and expected records. The spy at line 105 checks recursion-limit changes and the subclasses at lines 116–121 exercise accepted input types.

## Findings

1. **[pre-existing]** `test_contract.py:135–137` — `test_absent_roles_and_independence_between_calls` records the ID of the temporary list wrapping both results. Python can reuse that ID for the next input wrapper. I reproduced the collision with disjoint objects. Collect IDs from each live result separately to avoid the false failure.

2. **[pre-existing]** `test_contract.py:117–139` — The absent-role cases check snapshots and equality between calls without asserting the merged value. Two equally wrong results pass. Check that an absent base leaves the key absent and that either conflicting deletion retains the base member.

3. **[pre-existing]** `test_contract.py:59–93` — Repeated dependencies and swapped roles leave the choice of merge base underchecked. All 19 tests still passed when I forced every merge to use root, and separately when I selected left whenever left equaled base. Use a distinct non-root base and verify a right-only edit survives.

4. **[pre-existing]** `test_contract.py:172–175` — The root removal test checks only the child after it overwrites the root. Making root removal a no-op passed all tests. Assert that version `''` is null.

5. **[pre-existing]** `test_contract.py:195–197` — Any nonempty error passes. Replacing the patch message and cause with `HistoryError('oops') from None` passed all tests. Check the underlying message or cause.

6. **[pre-existing]** `test_contract.py:80–90` and `jsonpatch.py:130–142` — Copy uses a scalar, move is never exercised and patch equality lacks a boolean-versus-number case. All tests passed separately with aliased copies, move behaving as copy, and Python equality accepting `True == 1`.

7. **[pre-existing]** `test_contract.py:95–106` — The path test covers slash encoding and order. Disabling tilde escaping in `jsonmerge.pointer` or token decoding in `jsonpatch.pointer` passed all tests. Exercise a key containing both characters through a patch and a conflict.

8. **[pre-existing]** `test_contract.py:207–209` — Converting the transaction subclass to a plain list loses that part of the subclass check. Only the branch’s new `test_ordinary_subclasses_and_empty_version_name` caught rejection of list subclasses for transactions.

9. **[pre-existing]** `test_history.py:6–11` — Neither fork-history test evaluates a transaction. Disabling the entire ready loop in `build_history` passed all tests.