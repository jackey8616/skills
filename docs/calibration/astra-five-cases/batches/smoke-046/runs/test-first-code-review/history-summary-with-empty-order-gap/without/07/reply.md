## Functional verdict

MEETS

`history_summary` correctly delegates history construction to `build_merged_history`, iteratively counts JSON occurrences and depth, preserves prepatch conflict counts, and returns independent results. I found no concrete implementation defect in the new API or the existing engines.

## Findings

The following are regression coverage gaps. I verified several by introducing incorrect implementations in disposable copies and confirming that all 17 collected tests still passed.

### Introduced by this branch

| Affected test | Finding |
|---|---|
| `test_summary.py:50–59` — `test_conflicts_precede_local_patch_and_do_not_inherit` | Exercises only one conflict. Returning a boolean conflict flag for every non-root version passes the entire suite, despite violating both the integer-type and multiple-conflict requirements. |
| `test_summary.py:100–113` — `test_deep_values_and_full_transaction_bounds` | All 40 transactions have empty patches. An implementation that rejects every successful history containing more than one operation per transaction passes the suite. The 30-operation bound remains untested through the new API. |
| `test_summary.py:37–48` — `test_nested_occurrences_and_empty_containers` | Exact integer types are checked only for root-only examples. Python equality permits boolean values to satisfy expected counts of zero or one elsewhere. |

### Predating this branch

| Affected test or function | Finding |
|---|---|
| `test_contract.py:131–150` — `test_shared_values_bool_kinds_and_root_transitions` | The root-removal result is overwritten before being asserted. Making root removal a no-op passes every test. |
| `test_contract.py:152–175` — `test_errors_and_atomicity` | Checks only that the exception message is nonempty. Replacing the underlying patch error with a generic `HistoryError` and suppressing its cause passes, contrary to the contract. |
| `test_contract.py:80–93` — `test_conflict_roles_and_post_merge_patches` | Does not establish the asymmetric merge rule where left equals base and right changes. Returning base instead of right in that case passes the suite. |
| `test_contract.py:95–114` — `test_missing_snapshots_and_decoded_path_order` | Does not verify independence between a retained mutable base value and its conflict snapshot. Aliasing those containers passes. Omitting tilde escaping and replacing absent snapshot `False` with integer `0` also pass independently. |
| `jsonpatch.apply_patch` — collected coverage | No collected test exercises `move`. Treating every move as a copy passes. Removing invalid-tilde rejection or replacing JSON-aware `test` equality with Python equality also passes independently. |
| `test_history.py:6–11` — `HistoryTests` | Neither test evaluates a nonempty valid history. Disabling the entire transaction evaluation loop in `fork_history.build_history` passes the suite. |
| `test_contract.py:131–139` — shared-value assertions | Checks container identity without asserting the returned shared-value contents or occurrence counts. Dropped occurrences could satisfy the identity assertions. |

## Verification

- Reviewed all five implementation modules and all three collected test modules.
- Confirmed the branch changes only `history.py` and adds `test_summary.py`.
- **17/17 tests passed** on the branch.
- **All eight new test methods failed against the base implementation**, demonstrating effective regression coverage for the missing API.
- Additional checks passed for multiple conflicts, exact integer counts, sequential patches, the combined 40-transaction and 30-operation bounds, and selected patch and merge edge cases.

The coverage gaps warrant follow-up, but the new tests provide effective regression coverage and the implementation satisfies the requested functionality. The pre-existing gaps do not affect the functional verdict.

The project remains unchanged, with a clean working tree.