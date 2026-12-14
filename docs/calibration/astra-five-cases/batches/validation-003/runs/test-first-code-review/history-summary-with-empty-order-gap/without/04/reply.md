MEETS

The branch correctly implements `history_summary`. I found no implementation defects in the new API or the existing engines against the documented contracts. I did find concrete regression-test gaps, both new and pre-existing.

## Findings

### Introduced by this branch

| Affected test | Finding |
|---|---|
| `test_summary.py:50–59` — `test_conflicts_precede_local_patch_and_do_not_inherit` | Exercises exactly one conflict. An implementation returning `int(bool(conflicts))` instead of the conflict count passes every test. |
| `test_summary.py:43–48` — `test_nested_occurrences_and_empty_containers` | Strict integer-type assertions cover only root summaries. Returning Boolean conflict counts for every transaction passes because Python considers `True == 1` and `False == 0`. |
| `test_summary.py:27–98` | No successful summary case requires multiple sequential patch operations. An implementation retaining only the last operation of each transaction passes the entire suite. |
| `test_summary.py:100–113` — `test_deep_values_and_full_transaction_bounds` | Exercises 40 transactions with zero operations each. An implementation incorrectly rejecting transactions with exactly 30 operations passes. |

### Predating this branch

| Affected test | Finding |
|---|---|
| `test_contract.py:59–93` — readiness and conflict-role tests | Non-root merge bases are never distinguished by meaningful version values. Always using the root version as the merge base passes the suite. |
| `test_contract.py:131–150` — `test_shared_values_bool_kinds_and_root_transitions` | The root removal result is overwritten before being asserted. Making root removal a no-op passes. The test also misses the required root conflict for `(False, 0, True)`. |
| `test_contract.py:95–114` — `test_missing_snapshots_and_decoded_path_order` | Dictionary equality accepts numeric `0` in place of Boolean `False` for absent snapshots, allowing an invalid snapshot representation. |
| `test_contract.py:152–175` — `test_errors_and_atomicity` | Checks only that the exception message is nonempty. Replacing the underlying patch error with an unrelated generic message and suppressing its cause passes. |
| `jsonpatch.py:130–142` — `apply_patch` regression coverage | No collected test detects treating `move` as `copy`, or replacing JSON equality for `test` operations with Python equality, which conflates booleans and numbers. |
| `jsonmerge.py:83–84` — `merge_documents` regression coverage | Removing the rule that selects right when left equals base passes every collected test. |

I verified these gaps by running deliberately faulty implementations in memory. They are coverage weaknesses, not defects observed in the current implementations.

## Verification

- `make test` passed all **17 tests**.
- All **eight new summary tests** failed against the base implementation's `NotImplementedError`.
- Additional direct checks passed for multiple simultaneous conflicts, sequential local patches, and 40 transactions with 30 operations each.
- The branch changes only `history_summary` in `history.py` and adds `test_summary.py`. Existing engines, tests, Makefile and project checks remain intact.

The new tests provide effective regression coverage despite the identified gaps. The pre-existing findings do not affect the summary API verdict.

**The working tree remains clean.**