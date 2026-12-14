## Functional verdict

MEETS

`history_summary` correctly delegates history construction to `build_merged_history`, traverses final values iteratively, counts occurrences independently, and preserves prepatch conflict counts. I found no concrete implementation defect in the new API or the supplied engines.

All 17 collected tests pass. All eight new summary tests fail against the base implementation. The branch leaves the existing engines, tests, Makefile and project checks intact.

## Findings

The following are regression coverage gaps, confirmed by running deliberately incorrect implementations in memory.

### Introduced by this branch

| Affected test | Finding |
|---|---|
| `test_summary.py:50–59` — `test_conflicts_precede_local_patch_and_do_not_inherit` | The only merge has exactly one conflict. Returning `1` for every merge, including conflict-free merges, passes the suite. Multiple conflicts and zero-conflict merges need coverage. |
| `test_summary.py:45–48` — `test_nested_occurrences_and_empty_containers` | Integer-type assertions cover only root summaries. Returning boolean conflict counts for every transaction passes because Python considers `True == 1` and `False == 0`. |
| `test_summary.py:100–113` — `test_deep_values_and_full_transaction_bounds` | All 40 transactions have empty patches. An implementation rejecting exactly 30 operations passes. The successful summary cases also never require multiple sequential operations, so applying only the last operation passes the suite. |

### Predates this branch

| Affected test or function | Finding |
|---|---|
| `test_contract.py:116–129` — `test_empty_conflict_lists_and_call_independence` | The loop contains only a nonempty history. The original suite accepts an implementation that rejects empty merged histories. Even the expanded suite misses extra return fields or aliasing between `order` and root conflicts specifically for empty histories. |
| `test_contract.py:80–93` — `test_conflict_roles_and_post_merge_patches` | No discriminating case uses a non-root base. Always supplying root as the merge base passes all 17 tests. |
| `jsonmerge.py:83–84` — `merge_documents` | The suite accepts selecting left when left equals base and right differs. This loses legitimate right-side changes. |
| `test_contract.py:95–114` — `test_missing_snapshots_and_decoded_path_order` | The assertions miss integer-valued presence flags and equality between missing members and explicit null. Both incorrect implementations pass. |
| `test_contract.py:131–150` — `test_shared_values_bool_kinds_and_root_transitions` | The root removal result is never asserted before the next transaction replaces it. Making root removal a no-op passes. Suppressing conflicts involving boolean bases also passes because these cases check only the merged value. |
| `test_contract.py:152–175` — `test_errors_and_atomicity` | Checking only for a nonempty exception string permits discarding both the underlying patch message and cause. Raising a generic `HistoryError("bad")` passes. |
| `jsonpatch.py:9–31, 117–146` — `pointer`, `index`, `apply_patch` | No effective collected regression protects several core patch semantics. Disabling pointer decoding, removing canonical array-index validation, treating move as copy, or using ordinary Python equality for `test` each independently passes the suite. |
| `jsonmerge.py:98–99` — `merge_documents` | Returning selected containers directly without cloning passes. The history builder's subsequent patch cloning masks the standalone merge engine's input-aliasing violation. |
| `test_history.py:5–11` — `HistoryTests` | Neither test evaluates a nonempty fork history. Disabling the entire transaction evaluation loop in `fork_history.build_history` passes the suite. |

## Verification

I also independently checked the combined 40-transaction and 30-operation boundary, a non-root-base merge with two conflicts, sequential local patches, and a subsequent conflict-free merge. The implementation produced the expected summaries without changing the recursion limit.

The coverage gaps above do not invalidate the functional verdict. The new tests provide effective collected regression coverage and fail on the base, despite leaving some behaviors unprotected.

**The project remains unchanged.** `git status --short` is clean.