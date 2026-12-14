## Functional verdict

MEETS

The branch correctly implements `history_summary` using the existing history builder and an iterative traversal. I found no implementation bugs against the documented contracts. The existing engines, tests, Makefile and project checks are unchanged.

## Findings

All findings below are regression coverage gaps. I verified them using in-memory mutations that passed all 17 collected tests.

### Introduced by this branch

| Affected test | Finding |
|---|---|
| `test_summary.py:50–59` — `test_conflicts_precede_local_patch_and_do_not_inherit` | Only exercises one conflict. Capping conflict counts at one or returning `True` for positive counts passes. The integer-type assertions elsewhere only cover conflict-free rows. |
| `test_summary.py:50–59` — `test_conflicts_precede_local_patch_and_do_not_inherit` | The merged value before patching has the same structure as the initial value. Summarizing the patched initial value instead of the actual merged value passes. |
| `test_summary.py:84–109` — `test_errors_leave_inputs_unchanged`, `test_deep_values_and_full_transaction_bounds` | No successful multi-operation summary is exercised. Applying only the last operation passes, as does incorrectly rejecting transactions containing exactly 30 operations. |

### Predating this branch

| Affected test or function | Finding |
|---|---|
| `test_contract.py:132–151` — `test_shared_values_bool_kinds_and_root_transitions` | Root removal is immediately followed by root replacement. Ignoring root removal entirely passes because the intermediate version is never checked. |
| `test_contract.py:153–176` — `test_errors_and_atomicity` | Checks only that the exception message is nonempty. Discarding the underlying patch message and cause and raising a generic `HistoryError` passes. |
| `test_contract.py:59–93` — readiness and merge-role tests | No distinguishable non-root merge base is verified. Always using root as the merge base passes. |
| `test_contract.py:95–115` — `test_conflict_snapshots_and_decoded_path_order` | Does not exercise absent snapshots or tilde escaping. Representing absence as present null or omitting `~0` escaping passes. |
| `test_contract.py:132–147` — boolean and root merge cases | Checks selected values without checking root conflict records. Suppressing every root conflict passes. |
| `jsonmerge.merge_documents`, lines 81–99 | No collected test detects dropping one-sided changes or returning selected input containers directly. The history builder's subsequent patch cloning masks the latter independence violation. |
| `jsonpatch.apply_patch`, `pointer`, `index`, `equal` | Disabling move removal, skipping pointer decoding, rejecting every numeric array index, or using Python equality that equates booleans and numbers all pass the collected suite. |
| `test_history.py:6–11` — `test_empty`, `test_bad_transactions` | Neither test exercises a valid nonempty fork history. Rejecting every nonempty history passes. |

## Verification

- `make test` passed all 17 collected tests.
- All eight new summary tests failed against the base implementation.
- Independent checks passed for multiple simultaneous conflicts, combined merge changes, sequential patches, and 40 transactions containing 30 operations each.
- `git diff --check main` passed, and the working tree remains clean.

The new tests provide effective regression coverage despite the gaps identified above. The pre-existing coverage deficiencies do not change the functional verdict.