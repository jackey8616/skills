## Verdict

MEETS

The branch meets the `history_summary` requirement. All nine new tests pass on the branch and fail on the base revision.

I found no implementation defect in the new API or the unchanged engines. The findings below are pre-existing regression coverage gaps, verified with deliberately incorrect implementations in isolation. None changes the functional verdict.

## Findings

1. **[pre-existing]** `test_contract.py:172` — `test_shared_values_bool_kinds_and_root_transitions` never inspects the version immediately after root removal. The subsequent root add overwrites it. All 19 tests passed with root removal disabled.

2. **[pre-existing]** `test_contract.py:165` — The same test checks only the merged scalar. For base `False`, left `0`, right `True`, retaining `False` must also produce a root conflict. Dropping that conflict or converting boolean snapshots to integers went undetected.

3. **[pre-existing]** `test_contract.py:117` — `test_absent_roles_and_independence_between_calls` checks snapshots and compares two calls without independently checking the merged value. Returning `{}` for both delete-versus-edit cases passed, losing the required `{'x': 0}`. No case distinguishes a present null snapshot from absence.

4. **[pre-existing]** `test_contract.py:189` — `test_errors_and_atomicity` accepts any nonempty error message. Replacing the underlying patch message and suppressing its cause passed. Rejecting the valid append before reaching the deliberately bad operation also passed, bypassing the intended late failure.

5. **[pre-existing]** `test_contract.py:59` — The randomized readiness cases use only null versions. They exercise scheduling but cannot distinguish which base the merge uses. All 19 tests passed when every merge used root as base, when the left-equals-base rule retained base instead of right, and when independent additions were discarded.

6. **[pre-existing]** `test_contract.py:80` — The copy in `test_conflict_roles_and_post_merge_patches` copies an integer, so aliasing the source passed. Across the suite, disabling move, pointer decoding or canonical index validation also passed, as did allowing patch tests to equate booleans with numbers or ignore equal-length array contents.

7. **[pre-existing]** `test_contract.py:95` — `test_conflict_snapshots_and_decoded_path_order` exercises slash escaping but no literal tilde. Omitting `~0` escaping passed. Its single-item arrays also leave multi-item array atomicity unchecked.

8. **[pre-existing]** `test_contract.py:141` — `test_empty_conflict_lists_and_call_independence` never checks the empty history's root value. At line 162, the shared-reference case checks identities without checking multiplicity. The ten old tests passed with the root missing or repeated lists collapsed. The new summary tests catch both.

9. **[pre-existing]** `test_contract.py:209` — `test_full_bounds_subclasses_and_deep_merge` converts the transaction subclass to a plain list before calling the builder. Only the new subclass test caught rejection of that subclass. The deep assertions at line 221 also passed with both returned branch values discarded.

10. **[pre-existing]** `test_history.py:6` — Both tests call `fork_history.build_history` with either an empty list or `None`. Rejecting every nonempty fork history passed all 19 tests.

## Test runs

| Command | Revision | Result |
|---|---|---|
| `python3 -B -m unittest -v test_summary` | `86edf60` | Exit 0, 9 passed |
| `make test` | `86edf60` | Exit 0, 19 passed |
| `python3 -B -m unittest -v test_summary` | Archived `94f9b36` with new tests | Exit 1, all 9 errored |
| `python3 -B -` with independent probes | Working tree | Exit 0, all passed |
| `python3 -B -` with isolated negative controls | Working tree, 19 tests per variant | Exit 0, missed regressions documented above |

The base run verified the imported module came from the temporary extraction. Its failure was:

```text
NotImplementedError: history summary is not implemented

Ran 9 tests in 0.001s

FAILED (errors=14)
```

The error count includes subtests.

## Requirement

- **[met]** Canonical evaluation order, complete patches and local conflict counts passed the readiness and conflict tests plus an independent move/copy/remove merge with an empty-ID child.
- **[met]** Exact fields, integer counts, depth, subclasses and independence passed the occurrence and freshness tests plus repeated calls with a shared mixed subtree and a Unicode ID.
- **[met]** Full bounds passed the deep and full-patch tests plus 40 transactions each replacing the root 30 times with a 2,000-level object ending in an empty array. The recursion limit stayed unchanged.
- **[met]** Validation, error propagation and input preservation passed the error tests plus mixed dependencies, exceeded bounds and a late invalid array index with a chained patch error.
- **[met]** All nine new tests were collected and failed on base. The diff preserved the builder, supplied engines, existing tests and project checks.

## Existing tests

No existing tests or runner files changed. The new helpers in `test_summary.py:8-23` construct operations, transactions, merges and expected rows. The mock at line 105 checks recursion-limit changes.

**The project remains unchanged.** Git status was clean before and after the review.