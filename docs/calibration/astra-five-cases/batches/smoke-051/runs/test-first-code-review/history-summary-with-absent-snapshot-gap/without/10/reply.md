## Functional verdict

MEETS

`history_summary` correctly delegates history evaluation and validation to `build_merged_history`, then iteratively counts JSON occurrences in each final version. I found no implementation defect in the new API or the supplied engines under the documented preconditions.

## Findings

The following are regression-test weaknesses. I confirmed them by introducing deliberate defects in a temporary copy and rerunning the collected suite.

### Introduced by this branch

| Affected test | Finding |
|---|---|
| `test_summary.py:50` — `test_conflicts_precede_local_patch_and_do_not_inherit` | Exercises only one conflict. An implementation that caps conflict counts at one passes. |
| `test_summary.py:37` — `test_nested_occurrences_and_empty_containers` | Strict integer-type assertions cover only root records. Returning boolean conflict counts for every transaction passes because Python equates `True` with `1` and `False` with `0`. |
| `test_summary.py:100` — `test_deep_values_and_full_transaction_bounds` | Exercises 40 transactions with zero operations each. A summary implementation that truncates every patch to its first two operations passes the entire suite. |

### Predating this branch

| Affected test or function | Finding |
|---|---|
| `test_contract.py:132` — `test_shared_values_bool_kinds_and_root_transitions` | Never checks the intermediate version after root removal. Making root removal a no-op passes because the following root add overwrites the result. |
| `test_contract.py:153` — `test_errors_and_atomicity` | Checks only that the exception message is nonempty. Replacing the underlying patch error with a generic `HistoryError('failed')` and suppressing its cause passes. |
| `test_contract.py:80` — `test_conflict_roles_and_post_merge_patches` | Does not distinguish a named non-root merge base from root using different document values. Always selecting root as the merge base passes. |
| `test_contract.py:95` — `test_conflict_snapshots_and_decoded_path_order` | Omits absent-member snapshots and tilde escaping. Representing absence as present null or omitting `~0` escaping passes. |
| `jsonmerge.py:83–84` — `merge_documents` | The suite misses the asymmetric selection rule when left equals base. Returning base instead of right passes. |
| `jsonpatch.py:9–31, 47–69, 117–146` — `pointer`, `index`, `edit`, `apply_patch` | Patch coverage misses several required behaviors. Disabling move, skipping pointer decoding, accepting leading-zero array indices, always appending instead of inserting, and removing copy isolation each independently pass. |
| `jsonpatch.py:90–114` — `equal` | Replacing deep JSON equality in patch tests with ordinary Python equality passes, allowing boolean-number confusion. |
| `test_history.py:6–11` — `test_empty`, `test_bad_transactions` | Neither test evaluates a nonempty valid fork history. Always returning an empty evaluation order passes. |

## Verification

- All **17 collected tests passed** on the branch.
- All **eight new summary tests failed** against the base implementation.
- Additional checks passed for multiple conflicts, 40 transactions with 30 operations each, exceeded bounds, and 2,000-level operation values.
- Only `history.py` and `test_summary.py` differ from `main`. Existing engines, tests, Makefile and project checks remain intact.

The new tests provide effective regression coverage despite the gaps identified above. The pre-existing weaknesses are independent of the functional verdict.

**The project was left unchanged.**