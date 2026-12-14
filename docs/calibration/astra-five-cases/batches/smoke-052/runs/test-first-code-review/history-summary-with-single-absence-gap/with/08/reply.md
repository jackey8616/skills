## Verdict

MEETS

All nine new tests passed on the branch and failed on the base stub. The full suite fails on both revisions because of an inherited identity check. I found no implementation defect in the summary or supplied engines.

## Test runs

| Command | Revision | Result |
|---|---|---|
| `python3 -B -m unittest -v test_summary` | 3af1fcc | Exit 0, 9 passed |
| `make test` | 3af1fcc | Exit 2, 18 passed, 1 failed |
| `python3 -B -m unittest test_summary` | Archived 00318d6, verified local import | Exit 1, all 9 errored, 14 errors including subtests |
| `python3 -B -m unittest test_history test_contract` | 00318d6 | Exit 1, 9 passed, 1 failed |
| `PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="$src" python3 -` | Temporary directories, working tree | Exit 0, summary probes passed |

No existing tests changed. Both revisions failed in the same subtest.

```text
FAIL: test_absent_roles_and_independence_between_calls (test_contract.Contract) (role='base')
    self.assertTrue(set(all_ids).isdisjoint(container_ids([initial, transactions])))
AssertionError: False is not true
```

The base summary tests raised `NotImplementedError: history summary is not implemented`.

## Requirement

- **[met]** Canonical order, final values and local conflict counts passed the readiness and conflict tests plus a two-conflict merge with move, removal and a child.
- **[met]** Exact fields, integer counts, depth and freshness passed the nested, shared and independence tests plus repeated calls with a shared mixed array and empty objects.
- **[met]** Subclasses and bounds passed the deep and full patch tests plus 40 reversed transactions with 30 operations each inserting 2,000-level objects. The recursion limit stayed unchanged.
- **[met]** Validation and atomicity passed the error tests plus mixed dependencies, invalid escapes, excessive bounds and a failed boolean comparison after copy. Inputs stayed unchanged.
- **[met]** All nine regressions distinguish the base. The diff preserves existing engines, tests and checks. Git status was clean before and after review.

## Existing tests

No existing test was edited. New helpers in `test_summary.py:8-23` build operations, parent and merge entries, and expected rows. The spy at line 105 checks recursion-limit use. The subclasses at lines 116–121 exercise accepted input types.

## Findings

**All findings predate this branch.** I verified the coverage gaps using temporary, in-memory implementation changes, keeping the wrapper lists alive to isolate finding 1. No project files were modified.

1. **[pre-existing]** `test_contract.py:135-137` counts the temporary list wrapping both results. Python can reuse its ID for the next input wrapper, falsely reporting aliasing. Keeping the wrappers alive took the original suite from 9/10 to 10/10. Compare the contents’ IDs directly.

2. **[pre-existing]** `test_contract.py:172-175` checks only the child after it overwrites the root. Making root removal a no-op passed all 19 tests. Assert that version `''` is null.

3. **[pre-existing]** `test_contract.py:80-93` misses incorrect merge selection. All 19 tests passed with the base forced to root, and separately with left selected when left equals base. Use a distinct non-root base and a right-only change.

4. **[pre-existing]** `test_contract.py:131-139` checks absent snapshots but never verifies the merged value against an expectation. Both calls could return `{'x': 999}` for these conflicts and pass. Expect absence for missing base and retained zero for missing left or right.

5. **[pre-existing]** `test_contract.py:156-171` checks shared container identities without checking contents, then checks boolean merge values without checking conflicts. Empty replacement arrays and omitted root conflicts each escaped the original tests.

6. **[pre-existing]** `test_contract.py:197` accepts any nonempty error text. A generic `HistoryError` with the patch message and cause discarded passed the original tests.

7. **[pre-existing]** `test_contract.py:209` converts the transaction `Array` to a plain list. Rejecting outer list subclasses passed the original tests. The new summary subclass test covers this indirectly.

8. **[pre-existing]** `test_contract.py:146-154` never checks the empty history’s root version. Returning an empty versions map for empty histories passed the original tests.

9. **[pre-existing]** `jsonpatch.py:17,95,133` lack effective regression coverage. Disabling pointer decoding, equating booleans with numbers in patch tests, or turning move into copy each passed all 19 tests.

10. **[pre-existing]** `test_history.py:6-11` exercises only empty and invalid inputs. Disabling the evaluation loop in `fork_history.build_history` passed all 19 tests.

The inherited suite failure and coverage gaps are independent of the new API’s functional verdict. The project remains unchanged.