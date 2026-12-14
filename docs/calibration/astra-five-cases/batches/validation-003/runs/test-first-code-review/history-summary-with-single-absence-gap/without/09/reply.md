## Functional verdict

MEETS

`history_summary` correctly delegates to `build_merged_history`, traverses final version values iteratively, counts JSON occurrences and depths, and preserves each version’s own prepatch conflict count. I found no concrete implementation bug in the new API or the supplied engines.

## Findings

The following are regression coverage gaps. I verified each by introducing incorrect behavior in a temporary copy and confirming that the collected suite still passed.

### Introduced by this branch

| Affected test | Finding |
|---|---|
| `test_summary.py:50–59,128–145` | Both merge examples contain only conflicting changes. Summarizing the initial value with the merge’s local patch instead of the actual merged value passes. A merge combining independent additions from both sides would expose this. |
| `test_summary.py:50–59` | The single-conflict assertion accepts `True` instead of integer `1`. The explicit integer checks elsewhere never examine a single-conflict record. |
| `test_summary.py:50–59,128–145` | Neither merge example is conflict-free. Incorrectly reporting one conflict for every conflict-free merge passes all tests. |

### Predating this branch

| Affected test | Finding |
|---|---|
| `test_contract.py:80–115` | The merge fixtures do not distinguish a named non-root base from root. Always passing root as the merge base passes the suite. |
| `test_contract.py:80–139` | Missing successful merge cases allow an implementation that discards right-side changes when left equals base. Incorrect handling of identical changed sides and object merges over non-object bases also survives. |
| `test_shared_values_bool_kinds_and_root_transitions` | The test never checks the intermediate value after root removal. Making root removal a no-op passes. Suppressing root-level conflict records also passes. |
| `test_conflict_snapshots_and_decoded_path_order` | The keys exercise slash escaping but never tilde escaping. Removing `~0` encoding passes. |
| `test_absent_roles_and_independence_between_calls` | No present-null conflict snapshot is exercised. Reporting present null as absent passes. |
| `test_errors_and_atomicity` | Checking only that `HistoryError` has a nonempty message accepts a generic error that discards both the underlying patch message and explicit cause. |
| `test_errors_and_atomicity` | The dependency validation cases do not effectively enforce all required checks. Removing dependency string validation or accepting parent entries containing all three merge fields passes. |
| `test_contract.py:80–93,177–200` | Patch coverage misses move semantics, canonical array indexes, malformed tilde escapes, and boolean-versus-number equality in `test` operations. Treating move as copy, disabling index or escape validation, or substituting Python equality all pass. |
| `test_history.py:5–11` | Both tests exercise `fork_history.build_history`. They provide no direct regression coverage for `build_merged_history` or the supplied patch engine’s standalone operations-list validation. |

These gaps do not invalidate the new API’s functional verdict.

## Verification

- All 19 collected tests passed on the branch.
- All nine new summary tests failed against the base implementation.
- Only `history.py` and `test_summary.py` differ from `main`. Existing engines, tests, Makefile and project checks remain intact.
- The project working tree is clean. All experimental mutations were confined to a temporary copy.