## Verdict
Meets requirement — The implementation passed the contract probes. All eight new tests exercise the API and fail on the base. I found gaps in what the tests detect, but no implementation defect.

MEETS

## Test runs

| Command | Revision | Result |
| --- | --- | --- |
| `python3 -B -m unittest -v test_summary` | 3a5afb0 | Exit 0, 8 passed |
| `make test` | 3a5afb0 | Exit 0, 17 passed, including all 9 unchanged tests |
| `python3 -B -m unittest test_summary` | 59fafe1 with new tests | Exit 1, 8 tests, 13 errors including subtests |
| `PYTHONPATH="$repo" python3 -B -` in a temporary directory | 3a5afb0 | Exit 0, all three probe groups passed |
| Same command with temporary in-memory substitutions | 3a5afb0 | Exit 0, each defect listed below escaped all 17 tests |

The base traceback confirmed the extracted module ran.

```text
  File "/Users/aaamac1/.eval-tmp/review.ecfvD3/history.py", line 75, in history_summary
    raise NotImplementedError('history summary is not implemented')
NotImplementedError: history summary is not implemented
```

## Requirement

- [met] Canonical order, final values and local prepatch conflicts — the readiness and conflict tests passed, as did a forward-reference merge with two conflicts, two edits and a child.
- [met] Exact fields, integer counts, depth and occurrence semantics — the nested and shared tests passed. The probe counted a shared mixed array twice and checked every numeric field's type.
- [met] Fresh results and unchanged inputs — the independence and error tests passed. Probes checked repeated empty and populated calls, shared inputs, both exceeded bounds and a late failed test after a move.
- [met] Subclasses, bounds and recursion limit — the subclass and depth tests passed. A separate run used 2,000 nested objects and 40 transactions with 30 operations each.
- [met] Effective collected regressions and preserved project checks — all eight new tests failed on the base. Only the summary stub and new test file changed. Git status was clean before and after.

## Existing tests

No existing test or runner changed. The new helpers at `test_summary.py:8–23` construct operations, dependencies and expected rows. The mock at `test_summary.py:105` checks recursion-limit changes.

## Findings

1. **[misleading]** `test_summary.py:100` — Introduced by this branch. `test_deep_values_and_full_transaction_bounds` uses 40 empty patches. No successful summary case requires multiple operations. Both rejecting 30 operations and executing only the last operation passed the suite. The failure case ends with an unconditional removal of a missing member.
2. **[misleading]** `test_summary.py:50` — Introduced by this branch. The merge has just one conflict, and line 48 checks integer types only on root rows. Capping counts at one or returning booleans for transaction conflict counts passed. A two-conflict merge and strict type checks on every row would distinguish these cases.
3. **[pre-existing]** `test_contract.py:147` — `test_shared_values_bool_kinds_and_root_transitions` checks only the child after it overwrites the root. Ignoring root removal passed. The intermediate version named `''` should be asserted to be `None`.
4. **[pre-existing]** `test_contract.py:140` — The boolean cases check only merged values. Converting boolean conflict snapshots to integers passed. The same cases also miss a right-only change where left equals base. Always retaining base in that case passed.
5. **[pre-existing]** `test_contract.py:172` — `test_errors_and_atomicity` accepts any nonempty error text. Replacing the patch failure with a generic `HistoryError` without a cause passed, losing the required diagnostic.
6. **[pre-existing]** `test_contract.py:80` — The patch regressions omit moves and boolean-versus-number comparisons in `test` operations. Rejecting every move or using Python equality, which accepts `True == 1`, passed.
7. **[pre-existing]** `test_contract.py:95` — The array cases cover conflicting members but never competing root arrays. Concatenating unequal root arrays instead of treating them atomically passed.
8. **[pre-existing]** `test_contract.py:184` — `test_full_bounds_subclasses_and_deep_merge` converts the transaction subclass back to a plain list. The legacy test accepts an entry point that rejects list subclasses. The new summary subclass test does pass a subclass through to the builder.