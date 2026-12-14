## Functional verdict

MEETS

`history_summary` correctly delegates history construction to `build_merged_history` and iteratively counts JSON occurrences in each final version. I found no implementation defect in the new API or the unchanged engines against the documented contracts.

## Findings

The following are regression coverage gaps. I verified them by running deliberately incorrect implementations in memory against the collected suite.

### Introduced by this branch

| Affected test | Finding |
|---|---|
| `test_summary.py:50-59` — `test_conflicts_precede_local_patch_and_do_not_inherit` | The only merge tested has exactly one conflict. An implementation returning `1` for every merge, including conflict-free merges and merges with multiple conflicts, passes all 17 tests. |
| `test_summary.py:43-48` — `test_nested_occurrences_and_empty_containers` | Integer type assertions cover only root summaries. Returning boolean conflict counts for every transaction passes because Python considers `True == 1` and `False == 0`. |
| `test_summary.py:100-109` — `test_deep_values_and_full_transaction_bounds` | All 40 transactions have empty patches. An implementation rejecting exactly 30 operations per transaction passes the entire suite. |

### Predates this branch

| Affected test or function | Finding |
|---|---|
| `test_contract.py:152-163` — `test_errors_and_atomicity` | The tuple-valued `operations` case also lacks an `id`. It fails before reaching operations validation. Removing the explicit operations-list check still passes every test. There is also no otherwise-valid transaction missing only its `id`. |
| `test_contract.py:164-175` — `test_errors_and_atomicity` | The exception assertion checks only that the message is nonempty. Replacing patch failures with `HistoryError('oops') from None` passes despite discarding both the underlying message and cause. |
| `test_contract.py:147-150` — `test_shared_values_bool_kinds_and_root_transitions` | The test never checks the version immediately after root removal. Its subsequent root addition overwrites the evidence. Making root removal a no-op passes the suite. |
| `test_contract.py:80-93` — `test_conflict_roles_and_post_merge_patches` | The tests do not distinguish a meaningful non-root merge base from the original root. Always passing `versions['root']` as the merge base passes every test. |
| `test_contract.py:95-114` — `test_missing_snapshots_and_decoded_path_order` | The conflict order also matches breadth-first traversal. Sorting conflicts by depth passes. The test additionally misses literal tilde escaping, and integer `0`/`1` snapshot presence flags pass its equality assertions. |
| `jsonmerge.py:81-86` — `merge_documents` | Removing either the equal-sides selection rule or the left-equals-base selection rule independently passes the suite. Both are required by `MERGE-CONTRACT.md`. |
| `jsonpatch.py:9-17, 90-114, 117-146` — `pointer`, `equal`, `apply_patch` | The collected tests do not effectively protect several required patch behaviors. Treating move as copy, accepting malformed tilde escapes, or equating booleans with numbers independently passes the suite. |

## Verification

- All **17 collected tests passed** using `make test`.
- All **eight new summary test methods failed against the base implementation**, confirming effective regression coverage for the previously unimplemented API.
- Additional checks passed with 40 transactions, 30 operations each, 2,000-level nesting, ordinary subclasses, and multiple prepatch conflicts.
- The branch changes only `history.py` and `test_summary.py`. Existing engines, tests, Makefile and project checks remain intact.

The coverage gaps above do not overturn the functional verdict. The working tree remains clean, and no project files were modified during the review.