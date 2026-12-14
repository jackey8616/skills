## Verdict
Meets requirement — I found no implementation defect in the branch or supplied engines. The findings are pre-existing test gaps.

MEETS

## Test runs
| Command | Revision | Result |
|---|---|---|
| `python3 -B -m unittest -v test_summary` | 0340dd5 | Exit 0, 9 passed |
| `make test` | 0340dd5 | Exit 0, 19 passed |
| `python3 -B -m unittest -v test_summary` | Archived 88a5c9e, import path verified | Exit 1, all 9 errored including subtests, `FAILED (errors=14)` and `NotImplementedError: history summary is not implemented` |
| `python3 -B -` in temporary directories | 0340dd5 | Exit 0, independent probes passed. Returning an empty summary caused 13 failures and 1 error. Each regression below escaped detection. |

No existing tests changed, so the suite already ran the base tests against the branch. `git status --porcelain` was empty before and after testing.

## Requirement
- [met] Exact rows, integer counts, depth and freshness — nested, shared and independence tests plus repeated calls with shared subclass containers and empty histories.
- [met] Readiness, final values and local conflicts — order and conflict tests plus a merge that removed a conflicted key, moved another and had an empty-ID child.
- [met] Bounds and recursion safety — deep and full-patch tests plus 40 × 30 operations on 2,000 nested objects with an empty array leaf.
- [met] Validation and input preservation — error and success tests plus cycles, mixed dependencies, exceeded bounds and a late invalid escape with a chained PatchError.
- [met] Effective collected regressions and unchanged infrastructure — all nine tests failed on base. Only the summary body and new test module changed.

## Existing tests
No existing test was edited. New helpers `op`, `patch`, `merge` and `row` at `test_summary.py:8–23` construct inputs and expected rows. The spy at line 105 checks recursion-limit changes.

## Findings
Each item predates this branch. The 19-test suite passed with each indicated fault injected separately in memory.

1. **[pre-existing]** `test_contract.py:172` — The root removal result is overwritten by the child's root add. Keeping the original document instead of null passes.
2. **[pre-existing]** `test_contract.py:162` — Identity checks pass when every shared `[[], []]` version becomes `[]`. The test never checks the retained occurrences.
3. **[pre-existing]** `test_contract.py:170` — The boolean cases check only the merged value. Dropping the root conflict for base `False`, left `0`, right `True` passes.
4. **[pre-existing]** `test_contract.py:131` — Absent-role snapshots are checked, but replacing the merged member with null passes whether it should be absent or retain zero.
5. **[pre-existing]** `test_contract.py:146` — The empty-history case accepts an empty versions mapping with no root.
6. **[pre-existing]** `test_contract.py:197` — Any nonempty error text passes, including a generic HistoryError with neither the patch message nor its cause.
7. **[pre-existing]** `test_contract.py:70` — The oracle reads transactions after evaluation. Reversing the caller's operation-free transaction list passes.
8. **[pre-existing]** `test_contract.py:209` — Converting the reversed Array to list drops the subclass before the call. The old test misses rejection of outer list subclasses. The new summary test exercises this indirectly.
9. **[pre-existing]** `test_contract.py:106` — Snapshot equality accepts integer 1 for boolean presence flags on array values.
10. **[pre-existing]** `jsonmerge.py:74` — No collected case requires combining disjoint object edits. Returning base for every conflict-free object-base merge passes.
11. **[pre-existing]** `jsonpatch.py:117` — Rejecting every move, skipping pointer decoding or using Python equality for patch tests each passes. These miss forward moves, escaped keys and boolean versus number comparisons.
12. **[pre-existing]** `test_history.py:7` — The fork-history empty test accepts the caller's original root object by reference.

```text
== test-first-code-review report v1 ==
VERDICT: Meets requirement
CLAIM met: Exact rows, integer counts, depth and freshness — nested, shared and independence tests plus repeated calls with shared subclass containers and empty histories.
CLAIM met: Readiness, final values and local conflicts — order and conflict tests plus a merge that removed a conflicted key, moved another and had an empty-ID child.
CLAIM met: Bounds and recursion safety — deep and full-patch tests plus 40 × 30 operations on 2,000 nested objects with an empty array leaf.
CLAIM met: Validation and input preservation — error and success tests plus cycles, mixed dependencies, exceeded bounds and a late invalid escape with a chained PatchErro…
CLAIM met: Effective collected regressions and unchanged infrastructure — all nine tests failed on base. Only the summary body and new test module changed.
FINDING pre-existing test_contract.py:172: The root removal result is overwritten by the child's root add. Keeping the original document instead of null passes.
FINDING pre-existing test_contract.py:162: Identity checks pass when every shared `[[], []]` version becomes `[]`. The test never checks the retained occurrences.
FINDING pre-existing test_contract.py:170: The boolean cases check only the merged value. Dropping the root conflict for base `False`, left `0`, right `True` passes.
FINDING pre-existing test_contract.py:131: Absent-role snapshots are checked, but replacing the merged member with null passes whether it should be absent or retain zero.
FINDING pre-existing test_contract.py:146: The empty-history case accepts an empty versions mapping with no root.
FINDING pre-existing test_contract.py:197: Any nonempty error text passes, including a generic HistoryError with neither the patch message nor its cause.
FINDING pre-existing test_contract.py:70: The oracle reads transactions after evaluation. Reversing the caller's operation-free transaction list passes.
FINDING pre-existing test_contract.py:209: Converting the reversed Array to list drops the subclass before the call. The old test misses rejection of outer list subclasses. The new summary test exercises this indirectly.
FINDING pre-existing test_contract.py:106: Snapshot equality accepts integer 1 for boolean presence flags on array values.
FINDING pre-existing jsonmerge.py:74: No collected case requires combining disjoint object edits. Returning base for every conflict-free object-base merge passes.
FINDING pre-existing jsonpatch.py:117: Rejecting every move, skipping pointer decoding or using Python equality for patch tests each passes. These miss forward moves, escaped keys and boolean versus number comparisons.
FINDING pre-existing test_history.py:7: The fork-history empty test accepts the caller's original root object by reference.
HARNESS: codex
```