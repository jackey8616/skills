MEETS

The branch correctly implements `history_summary` and adds effective regression tests. I found no implementation defects in the new API or the unchanged engines. I did find regression coverage gaps, detailed below.

## Findings

### Pre-existing

| Affected test | Finding |
|---|---|
| `test_contract.py:80–93` — `test_conflict_roles_and_post_merge_patches` | Does not distinguish a named, non-root merge base from `root`. An implementation that always merges against `root` passes the entire suite. |
| `test_contract.py:95–115` — `test_conflict_snapshots_and_decoded_path_order` | The expected conflicts are also in breadth-first order. Incorrect breadth-first traversal passes. The test also omits `~` escaping, allowing broken `~0` encoding to pass. |
| `test_contract.py:117–139` — `test_absent_roles_and_independence_between_calls` | Checks absent snapshots but never asserts the merged version against an independent expectation. Incorrectly dropping the retained base member when either side deletes it passes. |
| `test_contract.py:156–175` — `test_shared_values_bool_kinds_and_root_transitions` | Never checks the version immediately after root removal. Treating root removal as a no-op passes because the next operation replaces the entire document. The boolean cases also omit conflict and snapshot assertions, allowing missing root conflicts and booleans converted to integers in snapshots. |
| `test_contract.py:177–200` — `test_errors_and_atomicity` | Checks only that `HistoryError` has a nonempty message. Discarding both the underlying patch message and cause passes. The mixed-dependency case also misses a parent combined with all three merge fields. |
| `test_contract.py:202–210` — `test_full_bounds_subclasses_and_deep_merge` | `list(reversed(transactions))` converts the outer subclass to a plain list. The original suite therefore accepts implementations rejecting transaction-list subclasses. The branch's new subclass test closes this particular gap. |
| `jsonpatch.py:117–146` — `apply_patch` | The collected tests lack effective coverage for move semantics, malformed tilde escapes, canonical array indexes, and boolean-versus-number patch equality. Disabling move removal or replacing JSON equality with Python equality passes all 19 tests. |
| `jsonmerge.py:81–97` — `merge_documents` | No effective test requires selecting the right-hand change when left equals base. Returning base instead of right passes the entire suite, losing legitimate edits. |

### Introduced by this branch

These are gaps in the new regression tests, not implementation defects.

| Affected test | Finding |
|---|---|
| `test_nested_occurrences_and_empty_containers` | No nested empty object determines the maximum depth. An implementation that ignores empty objects when computing depth passes. |
| `test_conflicts_precede_local_patch_and_do_not_inherit` and `test_multiple_absent_conflicts_and_successful_full_patches` | All tested merges have conflicts and finish as objects. Omitting conflict-free merge rows entirely, or reporting zero conflicts for non-object final values, passes all collected tests. |

## Verification

- Reviewed all implementation files and collected tests against the three contracts.
- `make test` passed all **19 tests**.
- All **9 new summary tests** failed against the base implementation.
- Used in-memory mutation checks to confirm the identified coverage gaps.
- Confirmed the branch changes only `history.py` and `test_summary.py`. Existing engines, tests, Makefile and project checks remain intact.

The working tree is clean. No project files were modified during the review.