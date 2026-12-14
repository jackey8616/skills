## Verdict

Meets requirement — the summary implementation passed the contract probes. I found gaps in regression coverage and no implementation defect.

MEETS

## Test runs

| Command | Revision | Result |
| --- | --- | --- |
| `python3 -B -m unittest -v test_summary` | 0586eb2 | Exit 0, 9 passed |
| `make test` | 0586eb2 | Exit 0, 19 passed, including all 10 unchanged tests |
| `python3 -B -m unittest -v test_summary` in extracted base | c9ffe79 | Exit 1, 9 tests, `FAILED (errors=14)` including subtests. Imported `/private/tmp/review.nBOKpp/history.py` and hit `NotImplementedError: history summary is not implemented` |
| `python3 -B -` with project on PYTHONPATH in a temporary directory | 0586eb2 | Exit 0, 7 independent cases passed |
| `python3 -B -` with in-memory negative controls | 0586eb2 | Exit 0. Each defect described below escaped the indicated tests |

No existing tests changed, so the suite already ran their base versions. Both `git status --porcelain` checks were clean.

## Requirement

- [met] Canonical order, final patched values and local prepatch conflicts — the readiness and conflict tests passed, as did a probe combining a conflict, two one-sided additions, a move and a child.
- [met] Exact fields, integer counts and depth per occurrence — nested and shared-value tests passed. The probe counted two references to the same mixed array and an empty object at depth 2000.
- [met] Fresh lists and records, ordinary subclasses and input preservation — independence and subclass tests passed. Repeated calls with shared subclass inputs produced disjoint results, including with no transactions.
- [met] HistoryError and failure atomicity — the error test and probes for a self-cycle, invalid escape after an edit, 31 operations and 41 transactions passed.
- [met] Full bounds without recursion-limit changes — the depth and bounds tests passed, plus 40 transactions of 30 deep pointer tests each on a 2000-level object.
- [met] Effective collected regressions and preserved project checks — all nine new tests failed on the base and passed here. The diff only replaces the summary stub and adds its tests.

## Existing tests

No existing tests or runner files changed. The new helpers in `test_summary.py:8-23` construct operations, dependencies and expected records. The spy at `test_summary.py:105` checks the recursion-limit requirement.

## Findings

These are specific coverage gaps. The new tests still exercise the API and catch the missing implementation on the base.

1. **[misleading]** `test_summary.py:50` and `test_summary.py:128` — **Branch**. Both merge examples produce the base value before the local patch. Returning the base for every merge while keeping real conflicts passed all nine summary tests. A one-sided addition that survives the patch would distinguish the merged value from the base.

2. **[misleading]** `test_summary.py:59` — **Branch**. The only expected conflict count of one uses equality alone. Returning `True` for one conflict passed all 19 tests because the strict type checks elsewhere cover only zero and two conflicts.

3. **[misleading]** `test_summary.py:84-88` — **Branch**. The malformed-history loop checks only the exception. Clearing the unknown-parent transaction list before raising passed all 19 tests. Input comparisons cover the later patch failure only.

4. **[pre-existing]** `test_contract.py:59` and `test_contract.py:80` — Non-root merge bases are indistinguishable from root in the ordering cases, and the role test uses root. Always supplying root as the base passed all 19 tests. So did separately discarding right-side changes when left equals base.

5. **[pre-existing]** `test_contract.py:156-175` — The root transition test overwrites the removed root before checking it and checks only the merged scalar for boolean cases. Making root removal a no-op or suppressing all root conflicts independently passed all 19 tests. The `False, 0, True` case should also assert a root conflict.

6. **[pre-existing]** `test_contract.py:195-197` — A nonempty error string does not establish that the patch message or cause survived. Raising a generic `HistoryError('bad') from None` passed all 19 tests.

7. **[pre-existing]** `test_contract.py:80-90` and `test_contract.py:189` — Copy uses a scalar and the failed equality test compares an array with a boolean. Aliasing copied containers, using Python equality for patch tests, treating move as copy, accepting invalid tilde escapes and allowing leading-zero indexes each passed all 19 tests independently.

8. **[pre-existing]** `test_history.py:6-11` — Neither fork-history test evaluates a transaction. Returning an empty evaluation order for every successful `build_history` call passed all 19 tests.