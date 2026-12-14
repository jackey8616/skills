## Verdict
Meets requirement — I found no implementation defect or ineffective new test. The coverage gaps below predate the branch.

MEETS

## Test runs

| Command | Revision | Result |
| --- | --- | --- |
| `python3 -B -m unittest -v test_summary` | 64370e4 | Exit 0, 9 passed |
| `make test` | 64370e4 | Exit 0, 19 passed |
| `python3 -B -m unittest -v test_summary` | Archived 9fad782 with new tests | Exit 1, all 9 errored, 14 errors including subtests |
| `python3 -B -` with project on `PYTHONPATH` | 64370e4, temporary directory | Exit 0, all three probe groups passed |
| `python3 -B -m unittest` | Temporary copies with individual regressions | All 19 passed for each fault listed below unless otherwise specified |

The base traceback identified the extracted `history.py` at line 75 and reported `NotImplementedError: history summary is not implemented`. No existing tests changed, so the full run included the original ten. Git status was clean before and after.

## Requirement

- [met] Exact rows, integer counts, depth and readiness order — the canonical, nested and shared tests plus a probe with repeated objects, empty containers and Unicode IDs.
- [met] Final patched values and local prepatch conflict counts — both conflict tests plus a probe merging false and zero, replacing the root and adding a child.
- [met] Fresh results and unchanged inputs — the independence and error tests plus repeated calls with shared data, empty histories and a late failing patch.
- [met] Validation and HistoryError propagation — the error test plus mixed dependencies, both exceeded bounds and a failed boolean comparison with a preserved PatchError cause.
- [met] Subclasses, bounds and recursion limit — the subclass and depth tests plus 40 reversed transactions each testing a 2,000-level mixed value 30 times.
- [met] Effective collected regressions — all nine failed on the base. A temporary rejection of list subclasses also failed the new suite.

Only the summary stub and new test file changed. The engines, builder, runner and checks are intact.

## Existing tests

No existing test or helper changed. The new helpers at `test_summary.py:8–23` construct patch and merge inputs and expected rows.

## Findings

1. **[pre-existing]** `history.py:56` — Always using root as the merge base passed. The readiness test varies dependencies with identical values. No test distinguishes a named non-root base from root when the choice affects the merge.
2. **[pre-existing]** `test_contract.py:177` — `test_errors_and_atomicity` accepts any nonempty error text. Dropping both the patch message and cause passed. Checking mixed forms only for `left` also passed, leaving parent plus base or right unguarded.
3. **[pre-existing]** `test_contract.py:156` — The next root add hides a no-op root removal. The boolean cases check values but miss suppressed conflicts. The shared case checks identities without checking contents, so replacing the patched `[[], []]` with `[]` passed.
4. **[pre-existing]** `test_contract.py:117` — The absent-role test checks snapshots but misses deletion of the retained base member on a delete/edit conflict. Reporting present null as absent also passed.
5. **[pre-existing]** `jsonmerge.py:83` — Dropping a right-only addition when the base member is absent passed. The conflicting additions in the summary tests do not exercise successful combination of disjoint edits.
6. **[pre-existing]** `test_contract.py:95` — The path test covers slash escaping and single-item arrays. Omitting tilde escaping or selecting the left array on conflicts involving longer base arrays passed.
7. **[pre-existing]** `jsonpatch.py:130` — No test exercises move. Skipping source removal passed. The copy in `test_conflict_roles_and_post_merge_patches` copies a number, so aliasing mutable copies also passed.
8. **[pre-existing]** `jsonpatch.py:140` — Reading test targets from the original document or equating booleans with numbers passed. The successful test runs before any edit and the failed comparison uses an array and false.
9. **[pre-existing]** `jsonpatch.py:9` — Disabling pointer decoding, accepting bad tilde escapes or allowing noncanonical digit indexes each passed.
10. **[pre-existing]** `test_contract.py:209` — Converting the outer Array to a plain list bypasses subclass handling. Rejecting transaction list subclasses passed all ten old tests. The new summary test catches it.
11. **[pre-existing]** `test_history.py:6` — The two fork tests cover only an empty history and invalid input. Disabling the entire `build_history` evaluation loop passed.