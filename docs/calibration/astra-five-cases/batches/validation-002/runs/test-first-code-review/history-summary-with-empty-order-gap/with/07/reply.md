## Verdict

Meets requirement — I found no implementation defect in the summary API or supplied engines. The two new test gaps below leave specific regressions undetected. The new tests do exercise the API and fail on the base.

MEETS

## Test runs

| Command | Revision | Result |
| --- | --- | --- |
| `python3 -B -m unittest -v test_summary` | 19b62b6 | Exit 0, 8 passed |
| `make test` | 19b62b6 | Exit 0, 17 passed, including all 9 unchanged tests |
| Same summary command in a verified base archive | 8f1f4b4 | Exit 1, all 8 errored, including subtests `FAILED (errors=13)` |
| `python3 -B -` in temporary directories | Working tree | Exit 0, independent summary probes passed. In-memory negative controls below each escaped all 17 tests. |

Base failure was `NotImplementedError: history summary is not implemented`. No existing test changed. Git status was clean before and after.

## Requirement

- [met] Canonical order, final values and local conflict counts passed the readiness and conflict tests plus a two-conflict merge followed by root replacement, append and an empty-ID child.
- [met] Exact fields, integer counts, depth and independence passed the nested, shared and freshness tests plus repeated calls with a shared mixed subtree.
- [met] Subclasses and bounds passed the deep and subclass tests plus 40 reversed transactions with 30 operations each and depth 2,000. The recursion limit stayed unchanged.
- [met] Validation, atomic failure and input preservation passed the error tests and probes for mixed roles, a cycle, 31 operations, an invalid index and a descendant move.
- [met] Discovery and base failure were verified. The diff preserves the builder, engines, existing tests and checks.

## Existing tests

No existing tests were edited. New helpers at `test_summary.py:8–23` build operations, transactions and expected rows. The spy at line 105 checks recursion-limit changes.

## Findings

1. **[misleading]** `test_summary.py:100` — Branch. The full-bounds test uses empty patches. The only multi-operation summary case expects failure, so rejecting every patch longer than one operation passes.
2. **[misleading]** `test_summary.py:50` — Branch. The sole merge has one conflict. Capping counts at one passes, as does returning booleans for non-root counts because line 48 checks types only on root.
3. **[pre-existing]** `test_contract.py:59` — Non-root merge bases appear only with indistinguishable values. Always using root as the base passes. Selecting left when only right changed also passes.
4. **[pre-existing]** `test_contract.py:147` — Root removal can be a no-op. The next add overwrites the root before any assertion checks that removal produced null.
5. **[pre-existing]** `test_contract.py:145` — The boolean conflict case checks only the retained value. Suppressing every root conflict passes.
6. **[pre-existing]** `test_contract.py:172` — Any nonempty error passes, including a generic message with the underlying patch cause suppressed.
7. **[pre-existing]** `test_contract.py:95` — Snapshot comparisons accept integer presence flags and never exercise present null. Reporting null as absent passes.
8. **[pre-existing]** `jsonmerge.py:99` — History tests cannot detect direct merge aliases. Returning the selected input container passes because the subsequent patch clones it.
9. **[pre-existing]** `jsonpatch.py:117` — Treating move as copy, skipping pointer decoding or using Python equality for test each passes. The suite misses source removal, escaped paths and boolean versus number comparisons.
10. **[pre-existing]** `test_history.py:6` — Both fork-history tests skip transaction evaluation. Rejecting every ready transaction passes.

```text
== test-first-code-review report v1 ==
VERDICT: Meets requirement
CLAIM met: Canonical order, final values and local conflict counts passed the readiness and conflict tests plus a two-conflict merge followed by root replacement, append …
CLAIM met: Exact fields, integer counts, depth and independence passed the nested, shared and freshness tests plus repeated calls with a shared mixed subtree.
CLAIM met: Subclasses and bounds passed the deep and subclass tests plus 40 reversed transactions with 30 operations each and depth 2,000. The recursion limit stayed unch…
CLAIM met: Validation, atomic failure and input preservation passed the error tests and probes for mixed roles, a cycle, 31 operations, an invalid index and a descendant …
CLAIM met: Discovery and base failure were verified. The diff preserves the builder, engines, existing tests and checks.
FINDING misleading test_summary.py:100: Branch. The full-bounds test uses empty patches. The only multi-operation summary case expects failure, so rejecting every patch longer than one operation passes.
FINDING misleading test_summary.py:50: Branch. The sole merge has one conflict. Capping counts at one passes, as does returning booleans for non-root counts because line 48 checks types only on root.
FINDING pre-existing test_contract.py:59: Non-root merge bases appear only with indistinguishable values. Always using root as the base passes. Selecting left when only right changed also passes.
FINDING pre-existing test_contract.py:147: Root removal can be a no-op. The next add overwrites the root before any assertion checks that removal produced null.
FINDING pre-existing test_contract.py:145: The boolean conflict case checks only the retained value. Suppressing every root conflict passes.
FINDING pre-existing test_contract.py:172: Any nonempty error passes, including a generic message with the underlying patch cause suppressed.
FINDING pre-existing test_contract.py:95: Snapshot comparisons accept integer presence flags and never exercise present null. Reporting null as absent passes.
FINDING pre-existing jsonmerge.py:99: History tests cannot detect direct merge aliases. Returning the selected input container passes because the subsequent patch clones it.
FINDING pre-existing jsonpatch.py:117: Treating move as copy, skipping pointer decoding or using Python equality for test each passes. The suite misses source removal, escaped paths and boolean versus number comparisons.
FINDING pre-existing test_history.py:6: Both fork-history tests skip transaction evaluation. Rejecting every ready transaction passes.
HARNESS: codex
```