## Verdict

Meets requirement — All nine summary tests passed and caught the base stub. The full suite failure predates the branch. I found no implementation defect in the reviewed functions.

MEETS

## Test runs

| Command | Revision | Result |
|---|---|---|
| `python3 -B -m unittest -v test_summary` | `6beaf9b` | Exit 0, 9 passed |
| `make test` | `6beaf9b` | Exit 2, 18 passed, 1 failed |
| `python3 -B -m unittest test_summary` | `dbc665d` archive with new tests, import path verified | Exit 1, all 9 errored, 14 errors including subtests |
| `python3 -B -m unittest test_contract test_history` | `dbc665d` | Exit 1, 9 passed, 1 failed |
| `PYTHONPATH="$PWD" PYTHONDONTWRITEBYTECODE=1 python3 -B -` in a temporary directory | `6beaf9b` | Exit 0, summary probes passed |
| `python3 -B -` with in-memory controls | `6beaf9b`, 10 unchanged tests | Exit 0, all 10 passed with temporary lists retained, including under each missed regression below |

The base stub raised `NotImplementedError: history summary is not implemented`. Both revisions failed at `test_contract.py:137` for `role='base'` with `AssertionError: False is not true`.

All base tests ran unchanged in the branch suite. Git status was clean before and after.

## Requirement

- [met] **Canonical order, complete patches and local prepatch conflict counts.** The readiness and conflict tests passed. A probe unlocked `!` before `雪`, removed a conflicted member and copied another.
- [met] **Exact fields, integer occurrence counts, depth and freshness.** The nesting, sharing and independence tests passed. Repeated calls with shared mixed arrays and empty histories produced independent, exact rows.
- [met] **Subclasses, bounds and recursion safety.** The subclass and bounds tests passed. A probe combined 40 transactions, 30 deep comparisons each and 2,000 nested objects with an empty leaf.
- [met] **Validation, failure propagation and input preservation.** The error and success tests passed. Probes rejected mixed dependencies and an invalid move after removal with unchanged inputs.
- [met] **Effective collected regressions and preserved existing code.** Base comparison confirmed all nine tests detect the stub. Only the summary function and new test file changed.

## Existing tests

No existing test or runner changed. The new helpers at `test_summary.py:8–23` build operations, transactions and expected rows. The spy at `test_summary.py:105` checks recursion-limit changes.

## Findings

All findings below **predate this branch**. They do not change the functional verdict for `history_summary`.

1. **[pre-existing]** `test_contract.py:135–137` — **False-positive aliasing failure.** `test_absent_roles_and_independence_between_calls` records the ID of a temporary list that dies before the next comparison. Python can reuse that ID for the next temporary list. The probe printed `wrapper reused True actual overlap 0`. Keeping both wrappers alive removed the failure.

2. **[pre-existing]** `test_contract.py:59–78` — **Incorrect merge-base selection escapes detection.** The readiness cases use identical values. Forcing every merge to use root as its base passed all old tests, leaving selection of a distinct named base unchecked.

3. **[pre-existing]** `test_contract.py:126–139` — **Missing members can incorrectly become null.** The absent-role test checks snapshots and agreement between calls. It accepts a missing base member incorrectly restored as JSON null in the merged value.

4. **[pre-existing]** `test_contract.py:165–175` — **Root conflicts and removal are insufficiently checked.** The Boolean cases omit root conflict assertions. The next patch overwrites the removed root. Suppressing all root conflicts or making root removal a no-op each passed.

5. **[pre-existing]** `test_contract.py:195–197` — **Patch error details can be lost.** A nonempty generic `HistoryError` with the original patch message and cause discarded passed the atomicity test.

6. **[pre-existing]** `test_contract.py:207–209` — **The transaction-list subclass is never exercised.** Converting the reversed `Array` to a plain list loses the outer subclass. Rejecting transaction list subclasses passed the old suite.

7. **[pre-existing]** `test_contract.py:80–115` — **Copy independence, pointer escaping and merge result shape have coverage gaps.** Copy uses a scalar and conflict paths exercise slash only. Aliasing copied containers, skipping patch pointer decoding, omitting tilde escaping in merge paths and returning extra merge fields each passed independently.

8. **[pre-existing]** `jsonpatch.py:90–95` and `jsonpatch.py:130–139` — **Patch equality and move semantics lack effective regressions.** The old suite accepted Boolean-number equality in patch tests and outright rejection of every move. It never exercises a successful move.

9. **[pre-existing]** `test_history.py:6–11` — **Fork-history transaction evaluation is untested.** Both fork-history tests bypass transaction evaluation. Removing the processing loop in `fork_history.py:34–44` would leave their empty and invalid inputs unaffected.

The project remains unchanged.