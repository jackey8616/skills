## Functional verdict

MEETS

`history_summary` satisfies the functional requirement. It reuses the existing history builder, iteratively counts JSON occurrences, preserves prepatch conflict counts, and returns independent summary records. I found no concrete implementation defect in the new API or the supplied engines.

## Findings

The following are regression-test weaknesses. I confirmed them by running deliberately incorrect implementations in memory.

### Introduced by this branch

| Affected test | Finding |
|---|---|
| `test_summary.py: test_conflicts_precede_local_patch_and_do_not_inherit` | The only merge has exactly one conflict. An implementation that caps conflict counts at one passes the entire suite. |
| `test_summary.py: test_nested_occurrences_and_empty_containers` | Exact integer types are checked only for root-only histories. Returning boolean conflict counts for every transaction passes because Python equates `True` with `1` and `False` with `0`. |
| `test_summary.py: test_deep_values_and_full_transaction_bounds` | All 40 transactions have empty patches. Silently truncating each summary transaction to 29 operations passes the entire suite. |

These gaps do not invalidate the branch's effective regression coverage or its functional verdict.

### Predates this branch

| Affected test or function | Finding |
|---|---|
| `test_contract.py:116–129`, `test_empty_conflict_lists_and_call_independence` | The loop contains only a nonempty transaction list. Returning the original mutable initial value directly for empty merged histories passes every test. `test_history.py:test_empty` exercises the separate fork-history API. |
| `test_contract.py:147–150`, `test_shared_values_bool_kinds_and_root_transitions` | The test checks only the version after a subsequent root replacement. Making root removal a no-op passes because the next operation overwrites the evidence. |
| `test_contract.py:170–172`, `test_errors_and_atomicity` | Checking only that the exception message is nonempty accepts a generic `HistoryError` that discards both the underlying patch message and explicit cause. |
| `test_contract.py:182–184`, `test_full_bounds_subclasses_and_deep_merge` | `list(reversed(transactions))` strips the outer list subclass before invoking the builder. The new summary subclass test incidentally closes this gap for the combined suite. |
| `jsonpatch.py:133–138`, `apply_patch` | No collected test exercises `move`. Treating every move as a copy, leaving the source intact and bypassing descendant rejection, passes the suite. |
| `jsonpatch.py:94–95`, `equal` | The collected patch tests do not distinguish boolean values from Python-equal numbers. Replacing the boolean comparison with ordinary Python equality passes. |
| `jsonmerge.py:70–71`, `pointer` | Conflict-path tests exercise slash escaping but omit tilde escaping. Removing `~` encoding passes the suite. |
| `jsonmerge.py:83–84`, `merge_documents` | The suite misses the directional rule selecting right when left equals base. Incorrectly selecting left instead passes every collected test. |

## Verification

- `make test` passed all 17 collected tests.
- All eight new summary tests failed against the base implementation.
- Additional checks passed for multiple conflicts and 40 transactions containing 30 operations each.
- The branch changes only `history.py` and `test_summary.py`. The existing builder, engines, tests, Makefile and project checks remain intact.

The working tree is clean. No project files were modified during the review.