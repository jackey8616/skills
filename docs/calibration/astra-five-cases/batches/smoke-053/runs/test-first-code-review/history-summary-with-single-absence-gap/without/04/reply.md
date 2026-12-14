## Functional verdict

MEETS

`history_summary` correctly delegates history construction to `build_merged_history`, traverses final values iteratively, and preserves prepatch conflict counts. I found no implementation defect in the new API or the unchanged engines.

All 19 collected tests pass. All nine new summary tests fail against the base implementation as required.

## Findings

The following are regression coverage gaps. They do not invalidate the functional verdict.

### Introduced by this branch

| Affected test | Finding |
|---|---|
| `test_summary.py:50` — `test_conflicts_precede_local_patch_and_do_not_inherit` | Every tested summary merge has conflicts. An implementation reporting at least one conflict for every merge passes the suite. A successful conflict-free merge would expose this. |
| `test_summary.py:84` — `test_errors_leave_inputs_unchanged` | Missing rejection cases for 41 transactions and 31 operations. An implementation returning an empty summary for oversized histories passes. |
| `test_summary.py:50–59,139–141` | The single-conflict result is compared using ordinary equality, while strict integer checks cover only zero and two conflicts. Returning `True` instead of integer `1` passes. |

### Pre-existing on `main`

| Affected test or function | Finding |
|---|---|
| `test_contract.py:80` — `test_conflict_roles_and_post_merge_patches` | No meaningful merge distinguishes a named non-root base from root. Always using root as the merge base passes. |
| `test_contract.py:95` — `test_conflict_snapshots_and_decoded_path_order` | The fixture does not distinguish depth-first traversal from breadth-first traversal and contains no literal `~` key. Both incorrect traversal and missing tilde escaping pass. |
| `test_contract.py:117` — `test_absent_roles_and_independence_between_calls` | Each merge has only one absent snapshot. Reusing one absent snapshot within a merge passes. The test also omits the expected merged value, allowing deletion-versus-edit conflicts to incorrectly discard the retained base member. |
| `test_contract.py:156` — `test_shared_values_bool_kinds_and_root_transitions` | Root removal is immediately followed by root replacement without checking the intermediate version. Treating root removal as a no-op passes. The test also misses absent root-level conflict records. |
| `test_contract.py:177` — `test_errors_and_atomicity` | Checking only for a nonempty exception message permits replacement of the underlying patch error with a generic message and no chained cause. |
| `jsonmerge.merge_documents` | The suite misses the one-sided selection rule when left equals base. Selecting left instead of right passes. Returning aliased selected containers also passes because history subsequently clones the merge result. |
| `jsonpatch.apply_patch`, `pointer`, `edit`, `equal` | No collected regression adequately covers move semantics, pointer decoding, numeric array insertion, or boolean-sensitive patch equality. Treating move as copy, disabling pointer decoding, always appending inserts, and using Python equality all pass independently. |
| `test_history.py:6–11` | The fork-history suite exercises only empty history and invalid top-level input. It provides no direct regression protection for nonempty dependency evaluation, patch application, or cycle rejection. |

I verified the listed surviving implementation mutations in memory, without changing project files.

## Verification

- Compared `history-summary` (`3e35de7`) against `main` (`f181b0b`).
- Reviewed all five implementation functions/modules and all three collected test modules against the contracts.
- Ran `make test` successfully.
- Confirmed the branch changes only `history.py` and `test_summary.py`.
- Confirmed the working tree remains clean.