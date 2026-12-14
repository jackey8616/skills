## Functional verdict

MEETS

`history_summary` correctly delegates history construction to `build_merged_history`, then iteratively counts JSON occurrences and maximum depth while preserving each version’s recorded conflict count. I found no implementation defect in the new API or the unchanged engines.

## Findings

The following are regression coverage gaps. I verified each by introducing incorrect behavior in a temporary copy and confirming that all 19 collected tests still passed.

| Origin | Affected test | Finding |
|---|---|---|
| Branch | `test_summary.py:50–59,128–145` | Both tested merges produce their base value before patching. An implementation that summarizes the patched base while discarding successful merge contributions passes. Add a merge combining independent changes from both sides. |
| Branch | `test_conflicts_precede_local_patch_and_do_not_inherit` | Only parent-child conflict inheritance is tested. A subsequent merge incorrectly inheriting its left dependency’s conflicts passes. |
| Branch | `test_summary.py:50–59` | The single-conflict case uses equality without checking integer type. Returning `1.0` for that conflict count passes. |
| Pre-existing | `test_shared_values_bool_kinds_and_root_transitions` | The root-removal result is never inspected before the next transaction replaces it. Making root removal a no-op passes. |
| Pre-existing | `test_shared_values_bool_kinds_and_root_transitions` | The shared-reference assertions check container independence without checking that both occurrences survive. Dropping an occurrence passes. The test also misses omitted root-level conflicts. |
| Pre-existing | `test_errors_and_atomicity` | Checking only for a nonempty exception message accepts a generic `HistoryError` that discards both the underlying patch message and cause. |
| Pre-existing | `test_absent_roles_and_independence_between_calls` | The test verifies conflict snapshots without checking the merged value. Incorrectly deleting a retained base member during a deletion-versus-edit conflict passes. |
| Pre-existing | `test_readiness_order_with_repeated_dependencies`, `test_full_bounds_subclasses_and_deep_merge` | Neither distinguishes a named non-root merge base from root sufficiently. Always using root as the merge base passes. |
| Pre-existing | `test_conflict_snapshots_and_decoded_path_order` | The fixtures omit tilde-containing keys and mixed-case ordering. Broken tilde escaping and case-insensitive traversal both pass. |
| Pre-existing | `test_contract.py` patch coverage | Treating move as copy, disabling pointer decoding, accepting leading-zero array indexes, or using Python equality for patch tests all pass independently. |
| Pre-existing | `test_contract.py` merge coverage | Selecting the unchanged side when left equals base, or refusing recursive object merges when the base is absent or non-object, passes. |
| Pre-existing | `test_errors_and_atomicity` | Rejecting otherwise valid transactions containing unrelated extra fields passes, despite the contract requiring those fields to be ignored. |

## Verification

- All 19 collected tests passed on the branch.
- All nine new summary tests failed against the base implementation.
- The branch changes only `history.py` and adds `test_summary.py`. Existing engines, tests, checks and Makefile remain intact.
- The working tree remains clean.

The coverage gaps above do not overturn the functional verdict. The new tests provide effective regression coverage despite the additional cases identified.