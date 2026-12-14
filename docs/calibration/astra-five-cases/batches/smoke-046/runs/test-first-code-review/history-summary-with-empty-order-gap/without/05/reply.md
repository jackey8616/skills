## Functional verdict

MEETS

`history_summary` correctly delegates history construction to `build_merged_history` and iteratively counts each final JSON value. I found no implementation defect in the new API or the supplied engines against the documented contracts.

## Findings

The following are concrete regression-test gaps. I verified them using in-memory implementation mutations that survived the relevant collected tests.

### Introduced by this branch

| Affected test | Finding |
|---|---|
| `test_conflicts_precede_local_patch_and_do_not_inherit` | Only exercises one conflict. An implementation returning `int(bool(conflicts))` instead of the actual count passes. |
| `test_nested_occurrences_and_empty_containers` | Exact integer-type assertions cover only root summaries. Returning boolean conflict counts for every transaction passes the suite. |
| `test_deep_values_and_full_transaction_bounds` | Exercises 40 transactions with zero operations each. An implementation rejecting every transaction containing more than one operation passes all summary tests, despite the required 30-operation bound. |

### Predating this branch

| Affected test or function | Finding |
|---|---|
| `test_empty_conflict_lists_and_call_independence`, `test_history.py:6-7` | The former never supplies an empty transaction list, and the latter tests the separate `build_history` API. The original suite accepts a `build_merged_history` implementation that rejects empty histories. The new summary tests incidentally close this gap. |
| `test_shared_values_bool_kinds_and_root_transitions`, `test_contract.py:147-150` | Root removal is immediately followed by unconditional root replacement. Returning the original document instead of null on removal passes. |
| `test_errors_and_atomicity`, `test_contract.py:170-172` | Checks only that the exception message is nonempty. Discarding both the underlying patch message and explicit cause passes. |
| `test_conflict_roles_and_post_merge_patches` | The tested merge does not distinguish a named non-root base from root. Always using root as the merge base passes the suite. |
| `merge_documents`, `jsonmerge.py:83-84` | Removing the rule that selects right when left equals base passes all collected tests. |
| `test_missing_snapshots_and_decoded_path_order` | Dictionary equality accepts integer `0` in place of the required boolean `False` for absent snapshots. |
| `test_shared_values_bool_kinds_and_root_transitions` | The root conflict's pointer and snapshots are unchecked. Encoding the root conflict path as `/` instead of `""` passes. |
| `apply_patch`, `jsonpatch.py:133-138` | No collected test distinguishes move from copy. Disabling move's removal and ancestry handling passes. |
| `pointer`, `jsonpatch.py:17` | Removing JSON Pointer token decoding passes. The escaped-path merge test exercises pointer encoding only. |
| `equal`, `jsonpatch.py:94-95` | Allowing patch `test` operations to equate booleans with numbers passes. The existing boolean tests exercise merge behavior instead. |

## Verification

- All **17 collected tests passed** under `make test`.
- All **8 new summary tests failed** against the base implementation.
- Additional checks passed for 40 transactions with 30 operations each, multiple simultaneous conflicts, and sequential post-merge patches.
- The branch changes only `history.py` and `test_summary.py`. Existing engines, tests, Makefile and project checks remain intact.

The new tests provide effective regression coverage despite the gaps identified above. The pre-existing coverage gaps do not affect the functional verdict.

**The working tree remains clean and unchanged.**