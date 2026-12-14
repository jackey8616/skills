## Functional verdict

MEETS

`history_summary` correctly delegates history evaluation to `build_merged_history` and iteratively counts each JSON occurrence. I found no implementation defect in the new API or the unchanged engines against the documented contracts.

## Findings

The following are regression coverage gaps. I confirmed several by running deliberately incorrect implementations in memory against the collected suite.

| Origin | Affected test or function | Finding |
|---|---|---|
| Branch | `test_summary.py:50` — `test_conflicts_precede_local_patch_and_do_not_inherit` | Only exercises a single conflict. An implementation that caps conflict counts at one passes every test. |
| Branch | `test_summary.py:37` — `test_nested_occurrences_and_empty_containers` | Exact integer types are checked only for root summaries. Returning boolean conflict counts for transaction summaries passes every test because Python equates `True` with `1` and `False` with `0`. |
| Branch | `test_summary.py:100` — `test_deep_values_and_full_transaction_bounds` | Exercises 40 transactions with empty patches. An implementation rejecting valid 30-operation transactions still passes every test. |
| Pre-existing | `test_contract.py:153` — `test_errors_and_atomicity` | Checks only that the exception message is nonempty. Replacing the underlying patch error with a generic message and suppressing its cause passes, violating the error-propagation contract. |
| Pre-existing | `test_contract.py:132` — `test_shared_values_bool_kinds_and_root_transitions` | Never checks the version immediately after root removal. Making root removal a no-op passes because the subsequent root addition overwrites the evidence. |
| Pre-existing | `test_contract.py:132` — `test_shared_values_bool_kinds_and_root_transitions` | Checks merged scalar values and types without checking their conflicts. Silently discarding every root-level conflict passes the suite. |
| Pre-existing | `jsonpatch.py:117` — `apply_patch` | The collected tests do not detect moves behaving as copies, disabled JSON Pointer decoding, or patch `test` using ordinary Python equality that conflates booleans and numbers. Each incorrect implementation passed all 17 tests independently. |
| Pre-existing | `test_contract.py:95` — `test_conflict_snapshots_and_decoded_path_order` | All expected snapshots are present. Missing-member conflicts, absence versus null, and independence of absent snapshots remain untested. |

## Verification

- All 17 collected tests passed through `make test`.
- All eight new summary tests failed against the base implementation.
- Independent checks passed for 40 transactions with 30 operations each, multiple simultaneous conflicts, and nested empty containers.
- The branch changes only `history.py` and `test_summary.py`. Existing engines, tests, Makefile, and project checks remain intact.

The new tests provide effective regression coverage despite the identified gaps. The pre-existing findings do not affect the functional verdict.

**The working tree remains clean.**