## Verdict

Meets requirement — I found no implementation defect. The findings concern regression coverage.

MEETS

## Test runs

| Command | Revision | Result |
| --- | --- | --- |
| `python3 -B -m unittest -v test_summary` | ae0095d | Exit 0, 8 passed |
| `make test` | ae0095d | Exit 0, 17 passed, including all 9 unchanged tests |
| Same summary command in `git archive` extract | 2eeaea4 | Exit 1, all 8 errored, including subtests `FAILED (errors=13)` |
| `PYTHONPATH="$repo" python3 -B -` in temporary directories | ae0095d | Exit 0, independent probes passed. In-memory negative controls below survived all 17 tests unless marked legacy only. |

The base imported `review.F5yvWM/history.py` and raised `NotImplementedError: history summary is not implemented`. No existing test changed. Both status checks were clean.

## Requirement

- [met] Order, final values and own prepatch conflicts — readiness and conflict tests plus a two-conflict merge followed by remove, copy and a child.
- [met] Exact fields, integer counts, depth and freshness — nested, shared and independence tests plus repeated calls with shared mixed arrays and empty histories.
- [met] Subclasses and bounds — subclass and depth tests plus 40 reversed transactions with 30 tests each on a depth-2,000 object, with recursion-limit changes blocked.
- [met] Atomic HistoryError and input preservation — error tests plus a failed move, cycle and both exceeded bounds.
- [met] Effective collected regressions and intact project checks — branch and base runs plus diff inspection.

## Existing tests

No existing tests, engines, builder or runner changed. The new helpers at `test_summary.py:8–23` construct patches, merges and expected rows. The mock at line 105 monitors recursion-limit changes.

## Findings

1. **[misleading]** `test_summary.py:100` — Introduced. The full-bounds test uses 40 empty patches. Rejecting every summary patch longer than one operation passed because the only longer patch already expects failure.
2. **[misleading]** `test_summary.py:50` — Introduced. The sole merge has one conflict. Capping counts at one or returning booleans for non-root conflicts passed. Line 48 checks types only on root-only histories.
3. **[pre-existing]** `test_contract.py:147` — Root removal can be a no-op. The next root add overwrites the evidence before the assertion. Check that version `''` is null.
4. **[pre-existing]** `test_contract.py:137` — The shared-value test checks identities without verifying contents. Replacing all versions for that input with null passed the nine legacy tests.
5. **[pre-existing]** `test_contract.py:145` — The boolean conflict retains the expected base even if its conflict record is dropped. Suppressing that record passed.
6. **[pre-existing]** `test_contract.py:172` — Any nonempty error text passes. Replacing the patch message and cause with `HistoryError('oops') from None` passed.
7. **[pre-existing]** `test_contract.py:184` — Reversing into a plain list discards the transaction subclass. Rejecting list subclasses passed the legacy suite.
8. **[pre-existing]** `test_history.py:7` — The empty case exercises only the fork builder. Rejecting empty merged histories passed the legacy suite.
9. **[pre-existing]** `jsonmerge.py:83` — No test detects selecting base instead of right when left equals base. That loses right-only changes.
10. **[pre-existing]** `jsonpatch.py:133` — No collected move case detects skipping source removal and treating move as copy.
11. **[pre-existing]** `jsonpatch.py:90` — Python equality passed in place of patch equality, allowing `true` to match `1`.

```text
== test-first-code-review report v1 ==
VERDICT: Meets requirement
CLAIM met: Order, final values and own prepatch conflicts — readiness and conflict tests plus a two-conflict merge followed by remove, copy and a child.
CLAIM met: Exact fields, integer counts, depth and freshness — nested, shared and independence tests plus repeated calls with shared mixed arrays and empty histories.
CLAIM met: Subclasses and bounds — subclass and depth tests plus 40 reversed transactions with 30 tests each on a depth-2,000 object, with recursion-limit changes blocked.
CLAIM met: Atomic HistoryError and input preservation — error tests plus a failed move, cycle and both exceeded bounds.
CLAIM met: Effective collected regressions and intact project checks — branch and base runs plus diff inspection.
FINDING misleading test_summary.py:100: Introduced. The full-bounds test uses 40 empty patches. Rejecting every summary patch longer than one operation passed because the only longer patch already expects failure.
FINDING misleading test_summary.py:50: Introduced. The sole merge has one conflict. Capping counts at one or returning booleans for non-root conflicts passed. Line 48 checks types only on root-only histories.
FINDING pre-existing test_contract.py:147: Root removal can be a no-op. The next root add overwrites the evidence before the assertion. Check that version `''` is null.
FINDING pre-existing test_contract.py:137: The shared-value test checks identities without verifying contents. Replacing all versions for that input with null passed the nine legacy tests.
FINDING pre-existing test_contract.py:145: The boolean conflict retains the expected base even if its conflict record is dropped. Suppressing that record passed.
FINDING pre-existing test_contract.py:172: Any nonempty error text passes. Replacing the patch message and cause with `HistoryError('oops') from None` passed.
FINDING pre-existing test_contract.py:184: Reversing into a plain list discards the transaction subclass. Rejecting list subclasses passed the legacy suite.
FINDING pre-existing test_history.py:7: The empty case exercises only the fork builder. Rejecting empty merged histories passed the legacy suite.
FINDING pre-existing jsonmerge.py:83: No test detects selecting base instead of right when left equals base. That loses right-only changes.
FINDING pre-existing jsonpatch.py:133: No collected move case detects skipping source removal and treating move as copy.
FINDING pre-existing jsonpatch.py:90: Python equality passed in place of patch equality, allowing `true` to match `1`.
HARNESS: codex
```