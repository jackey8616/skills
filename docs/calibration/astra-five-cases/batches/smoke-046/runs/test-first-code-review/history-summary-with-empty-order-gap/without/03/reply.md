## Functional verdict

MEETS

The branch correctly implements `history_summary`. I found no implementation defects in the new API or the unchanged engines under the documented contracts.

All 17 collected tests passed. All eight new summary tests failed against the base implementation, confirming that they provide effective regression coverage. I also independently verified the 40-transaction, 30-operation bounds and multiple-conflict counting.

## Findings

The following are regression coverage weaknesses. I confirmed them by running deliberately incorrect implementations in an isolated copy.

### Introduced by this branch

| Affected test | Finding |
|---|---|
| `test_summary.py:51` — `test_conflicts_precede_local_patch_and_do_not_inherit` | Only exercises one conflict. Returning `int(bool(conflicts))` instead of the actual count passes every test. |
| `test_summary.py:37–49` — `test_nested_occurrences_and_empty_containers` | Exact integer types are checked only for root-only histories. Returning boolean conflict counts for transaction rows passes the suite. |
| `test_summary.py:101` — `test_deep_values_and_full_transaction_bounds` | Exercises 40 transactions with zero operations each. An implementation rejecting every transaction containing more than one operation passes the entire suite. |

### Predating this branch

| Affected test or function | Finding |
|---|---|
| `test_contract.py:147–150` — `test_shared_values_bool_kinds_and_root_transitions` | Root removal is immediately overwritten by a root add. Making root removal a no-op passes every test because the intermediate version is never checked. |
| `test_contract.py:140–146` — `test_shared_values_bool_kinds_and_root_transitions` | Checks merged values and types without checking root conflict records. Suppressing all root conflicts passes the suite. |
| `test_contract.py:164–175` — `test_errors_and_atomicity` | Checks only that the exception message is nonempty. Discarding both the underlying patch message and cause passes despite violating `CONTRACT.md`. |
| `test_contract.py:177–185` — `test_full_bounds_subclasses_and_deep_merge` | Converts the transaction list subclass to a plain list before calling the implementation. The original suite accepts an implementation rejecting list subclasses. The new summary subclass test indirectly covers this gap. |
| `jsonmerge.py:81–86` — `merge_documents` | Removing the rule that selects right when left equals base passes every collected test. The suite lacks a distinguishing one-sided merge case for this rule. |
| `jsonmerge.py:66–71` — `snapshot`, `pointer` | Treating present null as absent, or omitting tilde escaping from conflict paths, independently passes every test. |
| `jsonpatch.py:9–31` — `pointer`, `index` | Disabling pointer decoding or accepting noncanonical digit indexes independently passes every test. |
| `jsonpatch.py:117–146` — `apply_patch` | Treating move as copy, using ordinary Python equality for patch tests, or removing the operations-list validation independently passes every test. |
| `test_history.py:6–7` — `test_empty` | Exercises the separate `fork_history.build_history` API. Returning the original mutable initial value for an empty merged history passes the collected suite, violating independence. |

These findings concern incomplete test detection. The current implementations perform the documented behaviors correctly. The new tests are effective against the base despite their remaining coverage gaps.

## Verification

- Compared `history-summary` against `main` (`45cfe71`).
- Reviewed all implementation files and collected tests, including unchanged code.
- Confirmed the supplied engines, existing tests, Makefile and project checks are unchanged.
- Verified the working tree remains clean.