## Verdict
Meets requirement

MEETS

I found no implementation defect in the summary or supplied engines. The findings concern regression coverage. The project remained clean.

## Test runs

| Command | Revision | Result |
| --- | --- | --- |
| `python3 -B -m unittest -v test_summary` | ec1f8f2 | 8 passed, exit 0 |
| `make test` | ec1f8f2 | 17 passed, exit 0 |
| Same summary command in verified archive | 3857eb3 | All 8 errored, 13 errors including subtests, exit 1 |
| `python3 -B -` with independent assertions | ec1f8f2, temporary directory | All passed, exit 0 |
| `python3 -B -m unittest discover` with individual faults injected | Temporary copies of ec1f8f2 | 17 passed, exit 0 for each fault below unless noted |

Base failure was `NotImplementedError: history summary is not implemented`. No existing tests changed, so the full run included all nine original tests.

## Requirement

- [met] Order, final values and local conflicts — readiness and conflict tests plus a two-conflict merge followed by move, remove and an empty-name child.
- [met] Exact fields, integer counts, depth and independence — occurrence and freshness tests plus repeated calls with shared mixed containers and empty histories.
- [met] Bounds and subclasses — depth and subclass tests plus 40 transactions with 30 operations each on a 2,000-level object, with recursion-limit monitoring.
- [met] Errors and input preservation — atomicity tests plus mixed dependencies, both exceeded bounds and an invalid index after a write.
- [met] Collected regressions fail on base. The diff preserves the builder, engines, prior tests and checks.

## Existing tests

No existing test changed. New helpers at `test_summary.py:8–23` construct operations, parent and merge entries, and expected rows. The spy at `test_summary.py:105` checks recursion-limit use.

## Findings

1. **[misleading]** `test_summary.py:100` — Branch. The full-bounds test uses 40 empty patches. Rejecting every 30-operation summary still passed. No successful summary test exercises a multi-operation patch.
2. **[misleading]** `test_summary.py:50` — Branch. The conflict test checks timing and inheritance but only produces one conflict. Capping counts at one or returning booleans for non-root conflicts passed. Line 48 checks integer types only on root.
3. **[pre-existing]** `test_contract.py:131` — The shared-value case checks identities without checking contents. Replacing transaction values of `[[], []]` with `[]` passed. Root removal is also invisible because the next patch overwrites root. Making removal a no-op passed.
4. **[pre-existing]** `test_contract.py:80` — Merge roles are insufficiently distinguished. Always using root as base, ignoring equal sides that differ from base, or skipping the left-equals-base rule each passed independently.
5. **[pre-existing]** `test_contract.py:95` — Missing-base snapshots and slash escaping are tested. Reusing a mutable present base in its snapshot or omitting tilde escaping still passed. The boolean case at line 140 also missed dropped conflicts on boolean results.
6. **[pre-existing]** `test_contract.py:172` — Any nonempty error text passes. Replacing the patch message with `bad` and suppressing the explicit cause passed.
7. **[pre-existing]** `jsonpatch.py:117` — The collected tests passed with move acting as copy, boolean tests accepting equal numbers, malformed tilde escapes accepted, or canonical index validation disabled.
8. **[pre-existing]** `test_contract.py:184` — Converting the transaction subclass to plain list hides rejection of list subclasses. All nine original tests passed that fault. The new subclass test caught it.
9. **[pre-existing]** `test_history.py:6` — Both legacy tests avoid valid nonempty histories. Disabling order recording in `fork_history.build_history` passed even though every valid nonempty history would raise a cycle error.