## Functional verdict

MEETS

`history_summary` correctly delegates history construction to `build_merged_history`, traverses final values iteratively, counts independent JSON occurrences, and preserves prepatch conflict counts. I found no implementation defects in the new API or the unchanged engines.

All 17 collected tests pass. All eight new tests fail against the base implementation.

## Findings

### Introduced by this branch

| Affected test | Finding |
|---|---|
| `test_summary.py:50–59` — `test_conflicts_precede_local_patch_and_do_not_inherit` | Only exercises a single conflict. An incorrect implementation that caps conflict counts at one passes the entire suite. |
| `test_summary.py:37–48` — `test_nested_occurrences_and_empty_containers` | Strict integer assertions cover only root summaries with empty transaction lists. Boolean counts on transaction summaries can escape detection because Python equates booleans with integers. |
| `test_summary.py:100–113` — `test_deep_values_and_full_transaction_bounds` | Exercises 40 transactions, but every patch is empty. An implementation rejecting summaries with more than two operations per transaction passes the entire suite, despite the required limit of 30. |

### Predating this branch

| Affected test or function | Finding |
|---|---|
| `test_contract.py:147–150` — `test_shared_values_bool_kinds_and_root_transitions` | The root removal is immediately followed by a root replacement. The intermediate version is never asserted. Making root removal a no-op passes every test. |
| `test_contract.py:152–175` — `test_errors_and_atomicity` | Checks only that `HistoryError` has a nonempty message. Discarding the underlying patch message and cause and raising a generic error passes every test. |
| `test_contract.py:95–114` — `test_missing_snapshots_and_decoded_path_order` | Dictionary equality accepts integer `0` and `1` in place of snapshot presence booleans. This incorrect implementation passes every test. |
| `jsonpatch.py:130–139` — `apply_patch` move handling | No collected test exercises `move`. Making every move a no-op passes the suite, leaving source removal, destination resolution and descendant rejection unprotected. |
| `jsonpatch.py:140–142` — `apply_patch` test handling | Replacing deep JSON equality with ordinary Python equality passes every test, despite incorrectly accepting `True` as equal to `1` and `False` as equal to `0`. |
| `test_contract.py:182–186` — `test_full_bounds_subclasses_and_deep_merge` | Converts the transaction-list subclass into a plain list before calling the implementation. The original suite cannot detect rejection of list subclasses. The branch's new summary subclass test now covers this indirectly. |
| `test_history.py:6–11` — `test_empty` and `test_bad_transactions` | These exercise `fork_history.build_history`, leaving empty merged histories untested by the original suite. The new summary tests now cover empty merged histories indirectly. |

## Verification

I confirmed the regression gaps using deliberately faulty implementations in temporary copies. I also independently verified a history combining 40 transactions, a 30-operation merge patch, multiple conflicts, and non-inherited conflict counts.

The branch changes only `history.py` and `test_summary.py`. The existing history builder, supplied engines, existing tests, Makefile and project checks remain intact.

**The project was left unchanged.**