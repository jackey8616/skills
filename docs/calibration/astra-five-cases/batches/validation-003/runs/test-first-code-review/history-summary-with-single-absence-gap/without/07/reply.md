## Functional verdict

MEETS

The branch implements `history_summary` correctly against the stated requirements. It preserves the existing history builder and engines, uses iterative traversal, and returns independent summaries. I found no concrete implementation bug in the new API or the supplied engines.

## Findings

The following are regression coverage gaps. I verified them using deliberately incorrect implementations loaded in memory, without modifying project files.

### Introduced by this branch

1. **`test_conflicts_precede_local_patch_and_do_not_inherit` and `test_multiple_absent_conflicts_and_successful_full_patches` — `test_summary.py:50–59,128–141`.** Both merge fixtures produce the same underlying value as their base before the local patch. All tests pass if summaries incorrectly apply merge patches directly to the base while retaining the correct conflict counts. A conflict-free merge combining independent additions would expose this.

2. **`test_conflicts_precede_local_patch_and_do_not_inherit` — `test_summary.py:55–59`.** The single-conflict result is checked only through ordinary equality. Returning `True` instead of integer `1` for that count passes the entire suite. The explicit integer checks elsewhere cover zero and two conflicts.

### Predates this branch

3. **`test_shared_values_bool_kinds_and_root_transitions` — `test_contract.py:165–175`.** The root-removal result is overwritten before inspection. Making root removal a no-op passes every test. The boolean merge cases also omit conflict assertions, allowing the required conflict for `(False, 0, True)` to disappear undetected.

4. **`test_conflict_roles_and_post_merge_patches` and `test_full_bounds_subclasses_and_deep_merge` — `test_contract.py:80–93,202–225`.** The fixtures fail to distinguish the named merge base from `root` in cases where that distinction affects the result. Always using `root` as the merge base passes the suite. Incorrectly retaining base when left equals base also passes.

5. **`test_absent_roles_and_independence_between_calls` — `test_contract.py:117–139`.** The test verifies snapshots and independence but omits the expected merged value. Incorrectly deleting a conflicted member when either side is absent passes. No case distinguishes a present null snapshot from absence either.

6. **`test_conflict_snapshots_and_decoded_path_order` — `test_contract.py:95–115`.** The fixture exercises slash escaping but omits tilde escaping. Its nested conflict already comes last, so breadth-first conflict ordering also passes. Both regressions survived verification.

7. **`test_errors_and_atomicity` — `test_contract.py:189–200`.** Checking only that the exception message is nonempty allows the implementation to discard both the underlying patch message and its explicit cause. Raising a generic `HistoryError("failed") from None` passes.

8. **`apply_patch` regression coverage — `jsonpatch.py:117–146`, `test_contract.py:80–93,177–200`.** The collected tests allow removal of `move` support, disabled pointer decoding, boolean–number equality in `test`, aliased container copies, replacement of nonexistent members, and implicit creation of missing parents. Each incorrect variant passed independently.

9. **`build_merged_history` validation coverage — `test_contract.py:177–188`.** No positive fixture verifies acceptance of unrelated transaction fields. Rejecting all extra fields passes the suite despite the contract explicitly allowing them.

## Verification

- `make test` passed all 19 collected tests.
- All nine new summary tests failed against the base implementation at `cfc55a2`.
- The branch changes only `history.py` and adds `test_summary.py`.
- `git diff --check main` passed. The working tree remains clean.

The new tests provide effective regression coverage overall. The additional gaps above do not invalidate the functional verdict.