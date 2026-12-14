## Functional verdict

MEETS

The branch implements `history_summary` correctly. It delegates validation, evaluation, patching and merging to the unchanged history builder, then iteratively counts each JSON occurrence. I found no concrete implementation defect in the new API or the existing engines.

## Findings

The following are regression coverage gaps. I confirmed that deliberately incorrect implementations of the identified behaviors can pass the collected suite using in-memory mutations.

### Introduced by this branch

| Affected test | Finding |
|---|---|
| `test_summary.py:50-59` — `test_conflicts_precede_local_patch_and_do_not_inherit` | The only merge tested has exactly one conflict. Reporting `1` for every merge passes, as does reducing conflict counts to zero or one. Neither conflict-free merges nor multiple conflicts are exercised. |
| `test_summary.py:37-48` — `test_nested_occurrences_and_empty_containers` | Exact integer types are checked only on root summaries. Returning boolean conflict counts for transaction summaries passes because Python considers `True == 1` and `False == 0`. |
| `test_summary.py:100-113` — `test_deep_values_and_full_transaction_bounds` | All 40 transactions have empty patches. An implementation rejecting exactly 30 operations passes. No successful summary test requires multiple operations in one patch, so applying only the last operation also passes. |

### Predating this branch

| Affected test or function | Finding |
|---|---|
| `test_contract.py:80-115` — merge regressions | Always using `root` as the merge base passes the suite. The tests also permit incorrect selection of the base when both sides agree or when only the right side changes. |
| `test_contract.py:95-115` — `test_conflict_snapshots_and_decoded_path_order` | Every expected snapshot is present. Incorrectly representing absence as present null passes. The fixture also permits breadth-first conflict ordering because its only nested conflict already comes last. |
| `test_contract.py:132-151` — `test_shared_values_bool_kinds_and_root_transitions` | The root-removal result is immediately overwritten without being checked. Treating root removal as a no-op passes. The shared-reference fixture checks container identities without verifying the complete returned values. |
| `test_contract.py:153-176` — `test_errors_and_atomicity` | The test checks only that the exception message is nonempty. Replacing the underlying patch error with a generic `HistoryError` and discarding its cause passes. |
| `jsonpatch.apply_patch`, `pointer`, `edit`, `equal` | Existing collected tests leave substantial patch behavior unprotected. Treating moves as copies, ignoring pointer decoding, always appending array insertions, permitting replacement of missing object members, using Python equality for `test`, and aliasing copied values all survive the suite. |

These gaps do not invalidate the new API’s functional verdict. The new tests provide genuine regression coverage despite the omissions above.

## Verification

- `make test` passed all **17 collected tests**.
- All **8 new summary tests** failed against the base implementation.
- Additional checks passed for multiple conflicts, conflict-free merges, sequential patches, and combined 40-transaction, 30-operation, 2,000-level inputs.
- The branch changes only `history.py` and `test_summary.py`. The existing builder, engines, tests, Makefile and project checks remain intact.
- The working tree remains clean.