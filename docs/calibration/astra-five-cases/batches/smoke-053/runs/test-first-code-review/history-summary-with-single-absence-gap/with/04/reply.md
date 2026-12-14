## Verdict
Meets requirement — the summary implementation passed the branch tests and independent probes. I found no implementation defect in the audited code.

MEETS

## Findings

All findings below predate the branch. They concern regression coverage and do not block the summary API.

1. **[pre-existing]** `test_contract.py:59` — `test_readiness_order_with_repeated_dependencies` varies dependencies over identical null values. The other merge cases also fail to distinguish a named non-root base from root. All 19 tests passed with every merge forced to use root as base.
2. **[pre-existing]** `test_contract.py:80` — `test_conflict_roles_and_post_merge_patches` checks a retained conflict but never requires an independent edit from either side to survive. All 19 tests passed when object merges discarded the merged value and patched the base instead. The new summary merge cases also leave this gap open.
3. **[pre-existing]** `test_contract.py:131` — `test_absent_roles_and_independence_between_calls` checks snapshots and compares calls without asserting the expected merged value. Dropping the retained base member on a delete-versus-edit conflict passed all 19 tests.
4. **[pre-existing]** `test_contract.py:165` — `test_shared_values_bool_kinds_and_root_transitions` checks the merged scalar but misses the root conflict for `(False, 0, True)`. Suppressing root conflicts or converting boolean base snapshots to integers each passed all 19 tests.
5. **[pre-existing]** `test_contract.py:172` — The same test overwrites the removed root before inspecting it. Making root removal a no-op passed all 19 tests. The intermediate version named `''` should be null.
6. **[pre-existing]** `test_contract.py:197` — `test_errors_and_atomicity` accepts any nonempty error text. Replacing the patch message with `failed` and suppressing the cause passed all 19 tests.
7. **[pre-existing]** `test_contract.py:209` — `test_full_bounds_subclasses_and_deep_merge` converts the transaction subclass to a plain list before calling the builder. Rejecting list subclasses escaped all ten old tests. The branch's `test_ordinary_subclasses_and_empty_version_name` now catches it.
8. **[pre-existing]** `jsonpatch.py:117` — `apply_patch` lacks effective checks for several operations. The copy in `test_contract.py:82` copies a number, so aliasing a mutable source escapes detection. Treating move as copy, skipping pointer decoding, accepting noncanonical digit indexes, and equating booleans with numbers in patch tests also each passed all 19 tests.
9. **[pre-existing]** `jsonmerge.py:70` — `test_conflict_snapshots_and_decoded_path_order` exercises slash escaping but no literal tilde. Removing `~0` escaping from `pointer` passed all 19 tests.
10. **[pre-existing]** `test_history.py:6` — `test_empty` and `test_bad_transactions` exercise only empty or invalid calls to `fork_history.build_history`. Disabling its evaluation loop passed all 19 tests.

## Test runs

| Command | Revision | Result |
| --- | --- | --- |
| `python3 -B -m unittest -v test_summary` | e4be654 | Exit 0, 9 passed |
| `make test` | e4be654 | Exit 0, 19 passed |
| `python3 -B -m unittest -v test_summary` | 927cafd with new tests | Exit 1, all 9 errored, 14 errors including subtests |
| `python3 -B -` independent probes | e4be654 | Exit 0, all passed |
| `python3 -B -` in-memory mutation runs via unittest | e4be654 | Exit 0 for both harnesses. Individual results above. |

The base imported `/Users/aaamac1/.eval-tmp/review.jg0iek/history.py` and reported `NotImplementedError: history summary is not implemented`. No existing test changed, so the full run included the original ten tests. Git status was clean before and after.

## Requirement

- [met] Canonical order, exact integer fields, occurrence counts and depth — the ordering, nested and shared-value tests plus a probe with shared subclass containers and empty leaves passed.
- [met] Final patched values and local prepatch conflicts — both summary conflict tests and a non-root merge with independent edits, a move and an addition passed.
- [met] Fresh lists and records, unchanged inputs and HistoryError propagation — independence and error tests plus repeated empty and populated calls and five invalid histories passed.
- [met] Subclasses, bounds and recursion limit — the depth, full-patch and subclass tests plus a combined 40 × 30 probe reaching depth 2,001 passed.
- [met] Effective collected regressions and preserved project checks — all nine new tests failed on base and passed on the branch. Only `history_summary` and the new test file changed.

## Existing tests

No existing tests, engines, runner or checks changed. The new `op`, `patch`, `merge` and `row` helpers construct inputs and expected records. The recursion-limit spy checks the explicit limit requirement.