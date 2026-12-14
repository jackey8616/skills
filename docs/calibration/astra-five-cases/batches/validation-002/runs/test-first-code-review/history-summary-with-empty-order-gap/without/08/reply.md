## Functional verdict

MEETS

The branch correctly implements `history_summary` by reusing `build_merged_history` and iteratively counting each final version’s JSON occurrences. I found no concrete implementation defects in the new API or the existing engines.

## Findings

These are regression coverage gaps. I confirmed them using in-memory implementation mutations, leaving the project unchanged.

### Introduced by this branch

| Affected test | Finding |
|---|---|
| `test_summary.py:50` — `test_conflicts_precede_local_patch_and_do_not_inherit` | Exercises exactly one conflict. All 17 tests pass if conflict counts are capped at one, or if non-root conflict counts are booleans. Python equality masks `True == 1`. |
| `test_summary.py:100` — `test_deep_values_and_full_transaction_bounds` | Exercises 40 transactions with zero operations each. All tests pass if `history_summary` incorrectly rejects transactions containing exactly 30 operations. |
| `test_summary.py:37` — `test_nested_occurrences_and_empty_containers` | Checks integer types only for root summaries of shallow values. Transaction summaries and positive conflict counts lack equivalent type assertions. |

### Predating this branch

| Affected test or function | Finding |
|---|---|
| `test_contract.py:80` — `test_conflict_roles_and_post_merge_patches` | Does not distinguish the named merge base from root. All tests pass if every merge uses root as its base. |
| `jsonmerge.py:83–86` — `merge_documents` | Neither one-sided change rule has effective regression protection. Removing either equality branch independently leaves all tests passing. |
| `test_contract.py:131` — `test_shared_values_bool_kinds_and_root_transitions` | Checks the merged value but misses the required root conflict for `(False, 0, True)`. Suppressing every root conflict passes the suite. |
| `test_contract.py:147–150` — same test | Root removal is followed by an unconditional root replacement. Making root removal a no-op passes every test because the intermediate version is never checked. |
| `test_contract.py:152` — `test_errors_and_atomicity` | Checks only that `HistoryError` has a nonempty message. Replacing the underlying patch error with a generic message and suppressing its cause passes. |
| `test_contract.py:177` — `test_full_bounds_subclasses_and_deep_merge` | `list(reversed(transactions))` discards the outer list subclass. The original nine tests pass when the builder rejects transaction-list subclasses. The new summary subclass test incidentally closes this gap. |
| `jsonpatch.py:9–17, 90–114, 117–146` — `pointer`, `equal`, `apply_patch` | Missing effective patch coverage. Treating move as copy, accepting malformed tilde escapes, treating booleans as numeric equals, or removing the operations-list validation each independently passes all 17 tests. |
| `test_contract.py:95` — `test_missing_snapshots_and_decoded_path_order` | Snapshot comparisons use Python equality without checking boolean types. Replacing every present snapshot’s `True` with integer `1` passes the suite. |

## Verification

- Reviewed all implementation files and all collected tests against the three contracts.
- `make test` passed all **17 tests**.
- All eight new summary tests failed against the base implementation.
- Additional independent checks passed for 40 transactions with 30 operations each, rejection of 31 operations, and multiple prepatch conflicts followed by complete replacement.
- Confirmed the existing builder, supplied engines, existing tests, Makefile and project checks are unchanged.
- Git working tree remains clean.

The new regression tests provide effective coverage despite the identified gaps. The pre-existing coverage deficiencies do not change the summary API verdict.