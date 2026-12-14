## Functional verdict

MEETS

`history_summary` satisfies the stated functional requirement. I found no concrete implementation defects in the new API or the unchanged engines.

The branch changes only `history.py` and adds `test_summary.py`. All 17 collected tests pass, and all eight new tests fail against the base implementation.

## Findings

The following are **regression coverage defects**. I verified them by introducing incorrect behavior in temporary copies and confirming that the relevant tests still passed.

### Introduced by this branch

| Affected test | Finding |
|---|---|
| `test_summary.py:50` — `test_conflicts_precede_local_patch_and_do_not_inherit` | Only exercises one conflict. Capping every conflict count at one passes the entire suite. Returning boolean conflict counts for transaction rows also passes. |
| `test_summary.py:100` — `test_deep_values_and_full_transaction_bounds` | Exercises 40 transactions with zero operations each. The suite passes even when `history_summary` rejects every valid transaction containing more than one operation. |
| `test_summary.py:27–59` — canonical readiness and conflict tests | No successful summary case exercises multiple sequential operations. Consequently, the tests do not establish that summaries reflect complete multi-operation patches. |

### Predating this branch

| Affected test or function | Finding |
|---|---|
| `test_contract.py:131–150` — `test_shared_values_bool_kinds_and_root_transitions` | Root removal is immediately followed by root replacement. Making root removal a no-op passes because the intermediate version is never checked. |
| `test_contract.py:152–175` — `test_errors_and_atomicity` | Checks only that the error message is nonempty. Replacing the underlying patch error with a generic message and suppressing its cause passes. |
| `test_contract.py:80–114` — merge conflict tests | Always using root as the merge base passes. No distinguishing case establishes that a different named base is honored. |
| `test_contract.py:95–114` — `test_missing_snapshots_and_decoded_path_order` | Treating present null snapshots as absent passes. The test exercises absence without contrasting it with present null. |
| `test_contract.py:177–195` — `test_full_bounds_subclasses_and_deep_merge` | Converts the transaction subclass to an ordinary list before calling the implementation. The original suite accepts an implementation rejecting transaction-list subclasses. The new summary tests incidentally cover this gap. |
| `test_history.py:6–11` — `test_empty`, `test_bad_transactions` | Exercise the separate `fork_history.build_history` API. The original suite passes when `build_merged_history` rejects empty histories. The new summary tests now detect that regression. |
| `jsonpatch.py:9–31, 90–114, 130–145` — `pointer`, `index`, `equal`, `apply_patch` | Collected tests tolerate disabled pointer decoding, noncanonical array indexes, moves behaving as copies, shallow copies, append-only array insertion, and Python equality conflating booleans with numbers. |
| `jsonmerge.py:74–100` — `merge_documents` | The suite tolerates disabling the left-equals-base selection rule, replacing deep left/right equality with identity, and returning selected containers without cloning. History-level copying masks the latter ownership defect. |

## Verification

- Branch `004382c` — 17 tests passed.
- Base `4b93f2a` — nine existing tests passed.
- Base with the new tests — all eight new test methods failed against the stub.
- Additional checks passed for multiple conflicts, sequential patches, and combined bounds of 40 transactions, 30 operations and 2,000-level values.

The new tests provide effective regression coverage despite the identified gaps. The pre-existing gaps do not change the functional verdict.

**The project remains unchanged.** All mutation experiments ran in temporary copies, and the working tree is clean.