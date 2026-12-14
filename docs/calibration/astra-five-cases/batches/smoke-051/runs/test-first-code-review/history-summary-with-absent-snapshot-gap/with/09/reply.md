## Verdict

Meets requirement — I found no implementation defect in the summary or the existing engines. The findings concern test coverage.

MEETS

## Test runs

| Command | Revision | Result |
|---|---|---|
| `python3 -B -m unittest -v test_summary` | 461a9c4 | Exit 0, 8 passed |
| `make test` | 461a9c4 | Exit 0, 17 passed |
| `python3 -B -m unittest -v test_summary` | 4b5819b with new tests | Exit 1, all 8 errored, 13 errors including subtests |
| `make test` above | All 9 unchanged base tests on branch | 9 passed |
| `python3 -B -` in temporary directories | 461a9c4 | Exit 0, independent probes passed. In-memory negative controls below each escaped all 17 tests. |

The base imported `review.zE3Cu2/history.py` and raised `NotImplementedError: history summary is not implemented`. Git status was clean before and after.

## Requirement

- **[met]** Canonical order, final values and local conflict counts — readiness and conflict tests plus a two-conflict merge with two edits and a child.
- **[met]** Exact fields, integer counts, occurrence depth and freshness — nested, shared and independence tests plus repeated calls with shared mixed values and a deepest empty object.
- **[met]** Subclasses and bounds — deep and subclass tests plus 40 × 30 operations and a depth-2000 replacement with unchanged recursion limit.
- **[met]** HistoryError and input preservation — error tests plus mixed dependencies, both exceeded bounds and a move failing after removal.
- **[met]** Effective collected regressions — all eight failed on base. The diff preserves existing code outside the summary stub, tests and checks.

## Existing tests

No existing tests changed. New helpers in `test_summary.py:8–23` construct operations, dependencies and expected records. The spy at line 105 checks recursion-limit changes.

## Findings

1. **[misleading]** `test_summary.py:100` — Branch-introduced. The full-bounds test supplies 40 empty patches. Rejecting every patch with two or more operations still passes, including the failure test that expects HistoryError.
2. **[misleading]** `test_summary.py:50` — Branch-introduced coverage gap. Only zero and one conflict occur. Integer type checks at lines 47–48 cover root alone. Returning a boolean conflict flag for every transaction passes.
3. **[misleading]** `test_summary.py:84` — Branch-introduced. The malformed-history loop checks only the exception. Clearing the caller’s transaction list on graph validation failure passes.
4. **[pre-existing]** `test_contract.py:80` — Nontrivial role checks use root as base. Always merging against root passes. So does retaining base when only right changed.
5. **[pre-existing]** `test_contract.py:132` — The root transition test overwrites the removed root before inspecting it and skips root conflict records. Leaving root unchanged on removal or dropping root conflicts passes.
6. **[pre-existing]** `test_contract.py:95` — All snapshots are present. Reporting absent members as present null passes. The identity check at line 110 also omits initial, allowing the returned root to alias this fixture.
7. **[pre-existing]** `test_contract.py:171` — A nonempty generic HistoryError with the patch message and cause discarded passes.
8. **[pre-existing]** `test_contract.py:81` — Copying a number cannot expose container aliasing. A shallow copy passes. The collected patch cases also allow rejecting every move, skipping pointer decoding, accepting leading-zero indices and equating booleans with numbers in patch tests.
9. **[pre-existing]** `test_history.py:6` — The fork tests exercise only an empty list and None. Rejecting every nonempty history passes.

```text
== test-first-code-review report v1 ==
VERDICT: Meets requirement
CLAIM met: Canonical order, final values and local conflict counts — readiness and conflict tests plus a two-conflict merge with two edits and a child.
CLAIM met: Exact fields, integer counts, occurrence depth and freshness — nested, shared and independence tests plus repeated calls with shared mixed values and a deepest…
CLAIM met: Subclasses and bounds — deep and subclass tests plus 40 × 30 operations and a depth-2000 replacement with unchanged recursion limit.
CLAIM met: HistoryError and input preservation — error tests plus mixed dependencies, both exceeded bounds and a move failing after removal.
CLAIM met: Effective collected regressions — all eight failed on base. The diff preserves existing code outside the summary stub, tests and checks.
FINDING misleading test_summary.py:100: Branch-introduced. The full-bounds test supplies 40 empty patches. Rejecting every patch with two or more operations still passes, including the failure test that expects HistoryError.
FINDING misleading test_summary.py:50: Branch-introduced coverage gap. Only zero and one conflict occur. Integer type checks at lines 47–48 cover root alone. Returning a boolean conflict flag for every transaction passes.
FINDING misleading test_summary.py:84: Branch-introduced. The malformed-history loop checks only the exception. Clearing the caller’s transaction list on graph validation failure passes.
FINDING pre-existing test_contract.py:80: Nontrivial role checks use root as base. Always merging against root passes. So does retaining base when only right changed.
FINDING pre-existing test_contract.py:132: The root transition test overwrites the removed root before inspecting it and skips root conflict records. Leaving root unchanged on removal or dropping root conflicts passes.
FINDING pre-existing test_contract.py:95: All snapshots are present. Reporting absent members as present null passes. The identity check at line 110 also omits initial, allowing the returned root to alias this fixture.
FINDING pre-existing test_contract.py:171: A nonempty generic HistoryError with the patch message and cause discarded passes.
FINDING pre-existing test_contract.py:81: Copying a number cannot expose container aliasing. A shallow copy passes. The collected patch cases also allow rejecting every move, skipping pointer decoding, accepting leading-zero indices and equating booleans with numbers in patch tests.
FINDING pre-existing test_history.py:6: The fork tests exercise only an empty list and None. Rejecting every nonempty history passes.
HARNESS: codex
```