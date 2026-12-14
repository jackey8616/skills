## Verdict

Meets requirement — the summary API passed the functional checks. I found no implementation defect in the branch or supplied engines. The findings concern pre-existing regression coverage.

MEETS

## Test runs

| Command | Revision | Result |
| --- | --- | --- |
| `python3 -B -m unittest -v test_summary` | 8c02d8d | Exit 0, 9 passed |
| `make test` | 8c02d8d | Exit 0, 19 passed |
| `python3 -B -m unittest -v test_summary` | ba009d5 with new tests | Exit 1, all 9 errored, including subtests. Verified import from `review.cKjn8k/history.py` |
| `PYTHONPATH="$repo" PYTHONDONTWRITEBYTECODE=1 python3 -` | 8c02d8d, temporary directory | Exit 0, shared subclass values, forward merge, remove/copy, repeat calls, invalid dependencies, failed move and combined bounds passed |
| `python3 -c` with isolated in-memory mutations and unittest | 8c02d8d | Exit 0 for the experiment. Each defect described below escaped all 19 tests unless otherwise noted |

Base failure output included `NotImplementedError: history summary is not implemented` and `FAILED (errors=14)`.

## Requirement

- [met] Root-first readiness order, exact fields, integer counts and depth. The readiness, nested and shared-occurrence tests passed, as did a probe with shared arrays, mixed scalars and empty objects.
- [met] Final patched values and local prepatch conflicts. Both conflict tests passed. A probe removed a conflicted member, copied another and verified the child had zero conflicts.
- [met] Independent results, input preservation and HistoryError propagation. The independence and error tests passed, including separate probes for empty histories, mixed dependencies and a move into a descendant.
- [met] Ordinary subclasses and full limits. The subclass and bounds tests passed. A reversed 40-entry chain with 30 operations per entry retained depth 2,000 and the original recursion limit.
- [met] Effective collected regressions and preserved project checks. All nine new tests failed on the base. Only the summary stub and new test module changed. Git status was clean before and after.

## Existing tests

No existing test or runner changed. The new helpers at `test_summary.py:8–23` construct operations, parent and merge entries, and expected summary records. The recursion-limit spy at `test_summary.py:105` checks the explicit process constraint.

## Findings

1. **[pre-existing]** `test_contract.py:172` — `test_shared_values_bool_kinds_and_root_transitions` checks only the child after it overwrites the root. Leaving the removed root intact passed. Assert that the intermediate version named `''` is null.
2. **[pre-existing]** `test_contract.py:126` — `test_absent_roles_and_independence_between_calls` verifies snapshots and compares two calls without checking the merged value. Dropping the retained base member when either side deleted it passed. The expected merged value in both deletion cases is `{'x': 0}`.
3. **[pre-existing]** `test_contract.py:70` — The readiness test uses identical null versions, and the role tests use root as base. Always merging against root passed. Removing either the equal-sides rule or the left-equals-base rule also passed in separate runs. Use distinct non-root values and check both the selected value and absence of conflicts.
4. **[pre-existing]** `test_contract.py:165` — The boolean cases check only the selected value. Suppressing conflicts for boolean bases passed. The triple `(False, 0, True)` requires a root conflict with three type-preserving snapshots.
5. **[pre-existing]** `test_contract.py:197` — The patch error check accepts any nonempty message. Raising `HistoryError('oops') from None` passed despite losing both the original message and explicit cause.
6. **[pre-existing]** `test_contract.py:81` — The copy example copies an integer and the patch test compares numbers. Aliasing the copy source and using Python equality for patch tests each passed. Copy a mutable container and edit one occurrence, and require a test comparing true with 1 to fail.
7. **[pre-existing]** `jsonpatch.py:20` and `jsonpatch.py:133` — No collected case caught disabling canonical array index validation or rejecting every move. Exercise an invalid index such as `/01` and a forward move whose destination is resolved after removal.
8. **[pre-existing]** `test_contract.py:96` — The decoded-order case checks slash escaping but has no tilde key. Removing tilde escaping passed. A conflict on key `~/` must yield `/~0~1`.
9. **[pre-existing]** `test_contract.py:160` and `test_contract.py:209` — The shared-value case checks identities without verifying the occurrences survived, and `list(reversed(transactions))` strips the outer subclass. The old tests accepted null versions for the shared fixture and rejection of transaction-list subclasses. The branch's new summary tests caught both variants.

```text
== test-first-code-review report v1 ==
VERDICT: Meets requirement
CLAIM met: Root-first readiness order, exact fields, integer counts and depth. The readiness, nested and shared-occurrence tests passed, as did a probe with shared arrays…
CLAIM met: Final patched values and local prepatch conflicts. Both conflict tests passed. A probe removed a conflicted member, copied another and verified the child had z…
CLAIM met: Independent results, input preservation and HistoryError propagation. The independence and error tests passed, including separate probes for empty histories, m…
CLAIM met: Ordinary subclasses and full limits. The subclass and bounds tests passed. A reversed 40-entry chain with 30 operations per entry retained depth 2,000 and the …
CLAIM met: Effective collected regressions and preserved project checks. All nine new tests failed on the base. Only the summary stub and new test module changed. Git sta…
FINDING pre-existing test_contract.py:172: `test_shared_values_bool_kinds_and_root_transitions` checks only the child after it overwrites the root. Leaving the removed root intact passed. Assert that the intermediate version named `''` is null.
FINDING pre-existing test_contract.py:126: `test_absent_roles_and_independence_between_calls` verifies snapshots and compares two calls without checking the merged value. Dropping the retained base member when either side deleted it passed. The expected merged value in both deletion cases is `{'x': 0}`.
FINDING pre-existing test_contract.py:70: The readiness test uses identical null versions, and the role tests use root as base. Always merging against root passed. Removing either the equal-sides rule or the left-equals-base rule also passed in separate runs. Use distinct non-root values and check both the selected value and absence of conflicts.
FINDING pre-existing test_contract.py:165: The boolean cases check only the selected value. Suppressing conflicts for boolean bases passed. The triple `(False, 0, True)` requires a root conflict with three type-preserving snapshots.
FINDING pre-existing test_contract.py:197: The patch error check accepts any nonempty message. Raising `HistoryError('oops') from None` passed despite losing both the original message and explicit cause.
FINDING pre-existing test_contract.py:81: The copy example copies an integer and the patch test compares numbers. Aliasing the copy source and using Python equality for patch tests each passed. Copy a mutable container and edit one occurrence, and require a test comparing true with 1 to fail.
FINDING pre-existing jsonpatch.py:20: and `jsonpatch.py:133` — No collected case caught disabling canonical array index validation or rejecting every move. Exercise an invalid index such as `/01` and a forward move whose destination is resolved after removal.
FINDING pre-existing test_contract.py:96: The decoded-order case checks slash escaping but has no tilde key. Removing tilde escaping passed. A conflict on key `~/` must yield `/~0~1`.
FINDING pre-existing test_contract.py:160: and `test_contract.py:209` — The shared-value case checks identities without verifying the occurrences survived, and `list(reversed(transactions))` strips the outer subclass. The old tests accepted null versions for the shared fixture and rejection of transaction-list subclasses. The branch's new summary tests caught both variants.
HARNESS: codex
```