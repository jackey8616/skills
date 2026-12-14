## Verdict

Meets requirement — All nine summary tests passed and caught the base stub. The full suite failure predates this branch.

MEETS

## Test runs

| Command | Revision | Result |
| --- | --- | --- |
| `python3 -B -m unittest -v test_summary` | 6e22092 | Exit 0, 9 passed |
| `make test` | 6e22092 | Exit 2, 18 passed, 1 failed |
| `python3 -B -m unittest test_summary` | 10229a5 with new tests | Exit 1, all 9 errored, 14 errors including subtests |
| `python3 -B -m unittest test_contract test_history` | 10229a5 | Exit 1, 9 passed, 1 failed |
| `python3 -B -` summary probes | 6e22092 | Exit 0, all assertions passed |
| `python3 -B -` identity trace and negative controls | 6e22092 | Exit 0, reproduced the false failure and confirmed the gaps below |

The base imported `review.Sqt05z/history.py` from the temporary archive. Its summary tests raised `NotImplementedError: history summary is not implemented`. Both full branch and original base runs reported the same failure.

```text
FAIL: test_absent_roles_and_independence_between_calls (test_contract.Contract) (role='base')
    self.assertTrue(set(all_ids).isdisjoint(container_ids([initial, transactions])))
AssertionError: False is not true
```

## Requirement

- [met] Canonical order, final values and local prepatch conflict counts — readiness and conflict tests plus a root conflict followed by replacement, copy and a child.
- [met] Exact fields, integer counts, depth and independence — nested, shared and freshness tests plus repeated calls with shared mixed containers and empty histories.
- [met] Subclasses, bounds and recursion limit — subclass and bounds tests plus 40 transactions of 30 operations on alternating objects and arrays at depth 2000.
- [met] Validation, patch errors and input preservation — atomicity tests plus mixed dependencies, a leading-zero index and a descendant move after an add.
- [met] Effective collected tests and intact engines and checks — base comparison and diff. Git status was clean before and after.

## Existing tests

No existing tests changed, so no restoration run was needed. New helpers in `test_summary.py:8–23` construct patches, merges and expected rows. The subclasses and recursion-limit spy exercise the stated compatibility requirements.

## Findings

1. **[pre-existing]** `test_contract.py:135` — The test records the ID of the temporary list wrapping both results. Python frees it before line 137 and can reuse its ID for the input wrapper. The trace showed ID `4420358528` twice with zero overlap among actual containers. Keeping both wrappers alive passed all three roles.

2. **[pre-existing]** `test_contract.py:117` — The absent-role test checks snapshots and compares two calls without checking the merged value against an oracle. Dropping `x` instead of retaining base `0` on deletion versus modification passed. The suite also accepted always returning the base for conflict-free object merges.

3. **[pre-existing]** `test_contract.py:172` — The root-removal test checks only the subsequent root add, which overwrites any result. Leaving the removed root unchanged passed. No collected test exercises move, so rejecting every move also passed.

4. **[pre-existing]** `test_contract.py:170` — The boolean cases check only the merged value. Suppressing the required root conflict for `(False, 0, True)` passed. At `test_contract.py:106`, dictionary equality also accepted integer `1` as the presence flag for array snapshots.

5. **[pre-existing]** `test_contract.py:197` — Checking only for a nonempty message accepted a generic `HistoryError` with neither the patch message nor an explicit cause.

All 19 tests passed with those deliberately incorrect behaviors injected in memory and the temporary wrappers kept alive. I found no implementation defect in the reviewed code. The project remains unchanged.