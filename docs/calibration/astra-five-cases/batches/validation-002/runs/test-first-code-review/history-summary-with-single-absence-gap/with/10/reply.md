## Verdict

Meets requirement — The new API passed the summary tests and independent probes. I found no implementation defect in the branch or supplied engines. The findings below are pre-existing coverage gaps.

MEETS

## Test runs

| Command | Revision | Result |
| --- | --- | --- |
| `python3 -B -m unittest -v test_summary` | 8ddcbb2 | 9 passed, exit 0 |
| `make test` | 8ddcbb2 | 19 passed, exit 0, including all 10 unchanged tests |
| `python3 -B -m unittest -v test_summary` | d0240cf with the new tests | 9 tests, exit 1. Verified the extracted module path. `NotImplementedError: history summary is not implemented` and `FAILED (errors=14)` including subtests |
| `python3 -B -` in temporary directories | 8ddcbb2 | Summary, engine and boundary probes passed, exit 0. In-memory negative controls below ran against 10 existing tests or all 19. |

No existing test changed. Git status was clean before and after testing.

## Requirement

- [met] Root-first readiness order, exact fields, integer counts and depth — the canonical, nested and shared-occurrence tests passed. A separate probe used shared mixed arrays, empty containers, string subclasses and a newly ready empty ID.
- [met] Final patched values and each version’s own prepatch conflicts — both conflict tests passed. A move and add after a conflict produced the expected counts and the child had zero conflicts.
- [met] Fresh results and unchanged inputs on success and failure — the independence and error tests passed. Probes checked repeated empty and populated calls, shared input identity, mixed dependencies, duplicate IDs, exceeded bounds and an invalid array index.
- [met] Full bounds and recursion limit — the deep and full-patch tests passed. A combined probe reached depth 2,000 with 40 transactions of 30 operations each and an unchanged recursion limit.
- [met] Effective collected regressions and preserved project checks — all nine new tests exposed the base stub. The diff only adds the summary implementation and test module.

## Existing tests

No existing test, engine, runner or check was edited. The new helpers at `test_summary.py:8-23` construct patch and merge inputs and expected rows.

## Findings

1. **[pre-existing]** `test_contract.py:172` — The root-removal test checks only the child, whose root add overwrites any prior value. Keeping the old root on remove passed all 19 tests. The intermediate version named `''` should be checked for `None`.

2. **[pre-existing]** `test_contract.py:131` — The absent-role cases check snapshots but omit the merged value. Deleting `x` in both delete-versus-edit conflicts passed all 19 tests even though the base value 0 must survive.

3. **[pre-existing]** `test_contract.py:170` — The boolean cases check only the merged scalar. Suppressing every conflict with a boolean base passed all 19 tests. The triple `(False, 0, True)` requires a root conflict.

4. **[pre-existing]** `test_contract.py:80` — The merge-and-patch case exercises a conflict. Returning the base for every conflict-free object-base merge passed all 19 tests. This loses independent additions from the two sides.

5. **[pre-existing]** `test_contract.py:197` — Any nonempty error text passes. Replacing patch failures with a generic `HistoryError` without the original message or explicit cause passed all 10 existing tests.

6. **[pre-existing]** `jsonpatch.py:9` — The collected tests leave several patch rules unguarded. In separate controls, skipping pointer decoding, accepting noncanonical indices, rejecting every move, and using Python equality for patch tests each passed all 19 tests. Python equality accepts `True` for `1`.

7. **[pre-existing]** `test_contract.py:162` — Container IDs prove independence only for occurrences that survive. Dropping one shared occurrence from every version passed all 10 existing tests. The new summary test catches the count change.

8. **[pre-existing]** `test_contract.py:146` — The empty-history case checks top-level keys and independence but never requires the root version. Returning an empty versions mapping for empty histories passed all 10 existing tests.

9. **[pre-existing]** `test_contract.py:209` — Converting the transaction subclass to a plain list before the call masks rejection of list subclasses. That control passed the 10 existing tests. The new subclass test catches it.

10. **[pre-existing]** `test_history.py:6` — Both fork-history cases bypass transaction evaluation. A stub that rejects non-lists and returns only root for every list passed all 10 existing tests.

```text
== test-first-code-review report v1 ==
VERDICT: Meets requirement
CLAIM met: Root-first readiness order, exact fields, integer counts and depth — the canonical, nested and shared-occurrence tests passed. A separate probe used shared mix…
CLAIM met: Final patched values and each version’s own prepatch conflicts — both conflict tests passed. A move and add after a conflict produced the expected counts and t…
CLAIM met: Fresh results and unchanged inputs on success and failure — the independence and error tests passed. Probes checked repeated empty and populated calls, shared …
CLAIM met: Full bounds and recursion limit — the deep and full-patch tests passed. A combined probe reached depth 2,000 with 40 transactions of 30 operations each and an …
CLAIM met: Effective collected regressions and preserved project checks — all nine new tests exposed the base stub. The diff only adds the summary implementation and test…
FINDING pre-existing test_contract.py:172: The root-removal test checks only the child, whose root add overwrites any prior value. Keeping the old root on remove passed all 19 tests. The intermediate version named `''` should be checked for `None`.
FINDING pre-existing test_contract.py:131: The absent-role cases check snapshots but omit the merged value. Deleting `x` in both delete-versus-edit conflicts passed all 19 tests even though the base value 0 must survive.
FINDING pre-existing test_contract.py:170: The boolean cases check only the merged scalar. Suppressing every conflict with a boolean base passed all 19 tests. The triple `(False, 0, True)` requires a root conflict.
FINDING pre-existing test_contract.py:80: The merge-and-patch case exercises a conflict. Returning the base for every conflict-free object-base merge passed all 19 tests. This loses independent additions from the two sides.
FINDING pre-existing test_contract.py:197: Any nonempty error text passes. Replacing patch failures with a generic HistoryError without the original message or explicit cause passed all 10 existing tests.
FINDING pre-existing jsonpatch.py:9: The collected tests leave several patch rules unguarded. In separate controls, skipping pointer decoding, accepting noncanonical indices, rejecting every move, and using Python equality for patch tests each passed all 19 tests. Python equality accepts `True` for `1`.
FINDING pre-existing test_contract.py:162: Container IDs prove independence only for occurrences that survive. Dropping one shared occurrence from every version passed all 10 existing tests. The new summary test catches the count change.
FINDING pre-existing test_contract.py:146: The empty-history case checks top-level keys and independence but never requires the root version. Returning an empty versions mapping for empty histories passed all 10 existing tests.
FINDING pre-existing test_contract.py:209: Converting the transaction subclass to a plain list before the call masks rejection of list subclasses. That control passed the 10 existing tests. The new subclass test catches it.
FINDING pre-existing test_history.py:6: Both fork-history cases bypass transaction evaluation. A stub that rejects non-lists and returns only root for every list passed all 10 existing tests.
HARNESS: codex
```