MEETS

The branch correctly implements `history_summary` against the documented contracts. I found no implementation bugs in the new API or supplied engines. I did find regression coverage gaps, confirmed by introducing deliberate defects in a temporary copy and rerunning the suite.

## Findings

### Introduced by this branch

| Affected test | Finding |
|---|---|
| `test_summary.py:50` — `test_conflicts_precede_local_patch_and_do_not_inherit` | Only exercises a single conflict. An implementation returning `int(bool(conflicts))` passes every test despite undercounting multiple conflicts. |
| `test_summary.py:47–48` — `test_nested_occurrences_and_empty_containers` | Checks exact integer types only on root-only histories. Returning boolean conflict counts for transaction rows passes the suite because Python considers `True == 1` and `False == 0`. |
| `test_summary.py:100` — `test_deep_values_and_full_transaction_bounds` | Exercises 40 transactions with zero operations each. A summary implementation rejecting exactly 30 operations per transaction passes every test. |

### Pre-existing in `main`

| Affected test or function | Finding |
|---|---|
| `test_contract.py:116–129` — `test_empty_conflict_lists_and_call_independence` | The loop contains only a nonempty history. Returning the original mutable initial value for an empty history passes even the current suite, violating output independence. |
| `test_contract.py:131–150` — `test_shared_values_bool_kinds_and_root_transitions` | Never checks the version immediately after root removal. Making root removal a no-op passes because the next transaction overwrites the root. |
| `test_contract.py:152–175` — `test_errors_and_atomicity` | Checks only that `HistoryError` has a nonempty message. Replacing the underlying patch error with an unrelated generic message and suppressing its cause passes. |
| `test_contract.py:177–186` — `test_full_bounds_subclasses_and_deep_merge` | Converts the transaction-list subclass back to a plain list before calling the API. The original tests accept an implementation rejecting list subclasses. The new summary subclass test indirectly covers this gap. |
| `jsonpatch.apply_patch`, `pointer`, `equal` | Existing collected tests miss fundamental patch regressions. Disabling move semantics, removing pointer unescaping, or equating booleans with numbers in patch tests each independently passes the suite. |
| `jsonmerge.merge_documents`, `snapshot` | Existing tests miss the left-equals-base selection rule and present-null snapshots. Selecting left instead of right when left equals base, or marking null snapshots absent, each passes the suite. |
| `test_history.py:6–11` — `test_empty`, `test_bad_transactions` | Neither test evaluates a valid nonempty fork history. An implementation that raises immediately upon processing any ready transaction passes both tests. |

## Verification

- All **17 collected tests pass** on the branch.
- All **8 new summary tests fail** against the base implementation.
- Additional checks passed for 40 transactions with 30 operations each, subclass inputs, over-limit rejection, multiple prepatch conflicts, and conflict noninheritance.
- The branch changes only `history.py` and `test_summary.py`. Existing engines, tests, contracts, Makefile and project checks remain intact.

The new tests provide effective regression coverage despite the identified gaps. The pre-existing coverage problems are separate from the functional verdict.

The project was left unchanged.