## Verdict

Meets requirement — I found no implementation defect in the summary or supplied engines. The findings concern regression coverage.

MEETS

## Test runs

| Command | Revision | Result |
|---|---|---|
| `python3 -B -m unittest -v test_summary` | 3658470 | Exit 0, 8 passed |
| `make test` | 3658470 | Exit 0, 17 passed, including all 9 unchanged tests |
| Same summary command in extracted base with new tests | d9a3aa9 | Exit 1, all 8 errored, `FAILED (errors=13)` including subtests |
| `python3 -B -` in temporary directories | 3658470 | Exit 0, summary and engine probes passed |
| `python3 -B -m unittest discover` or `python3 -B -m unittest test_contract test_history` | Temporary copies with individual faults | Exit 0 for the gaps below, 17 or 9 passed respectively |

The base traceback reached `review.Ir3ru9/history.py` line 75 and reported `NotImplementedError: history summary is not implemented`. No existing tests changed. Git status was clean before and after.

## Requirement

- [met] Canonical order and exact integer statistics — readiness, nested and shared tests plus a shared mixed array under two keys and Unicode IDs.
- [met] Final patches and local conflicts — conflict test plus a two-conflict merge with remove, copy and a child.
- [met] Fresh results and unchanged inputs — independence and error tests plus repeated calls, caller mutation, invalid graphs, overflows and a failed move with its cause.
- [met] Subclasses and limits — deep and subclass tests plus 40 transactions of 30 operations on a 2,000-level object with recursion-limit changes blocked.
- [met] Effective collected regressions and preserved project checks — base comparison and full suite. Only the summary stub and new test file changed.

## Existing tests

No existing test or runner changed. `test_summary.py:8–23` adds operation, transaction and expected-row helpers. Lines 105 and 116–121 check recursion-limit use and ordinary subclasses.

## Findings

1. **[misleading]** `test_summary.py:100` — Branch. The full-bounds test uses zero operations per transaction. Rejecting exactly 30 still passed all 17 tests.
2. **[misleading]** `test_summary.py:50` — Branch. Only zero and one conflict occur. Returning a 0/1 presence flag as an integer passed all 17 tests. The independent probe verified two.
3. **[pre-existing]** `test_contract.py:147` — Root add overwrites the unchecked removal. Making root removal a no-op passed. Lines 140–146 also miss the root conflict for False, 0 and True. Suppressing root conflicts passed.
4. **[pre-existing]** `test_contract.py:80` — Merge roles never require a distinct non-root base. Always using initial as base passed, as did returning base when left equals base and right differs.
5. **[pre-existing]** `test_contract.py:172` — Any nonempty error passes. Replacing the patch message and dropping the cause with `raise HistoryError('oops') from None` passed.
6. **[pre-existing]** `test_contract.py:184` — Reversing into a plain list loses the transaction subclass. The original nine tests accepted exact-type restrictions on transactions, operations and IDs. The new tests cover these.
7. **[pre-existing]** `test_history.py:6` — The empty case calls only fork history. Rejecting empty merged histories passed the original nine tests. New summary tests now exercise this path.
8. **[pre-existing]** `jsonpatch.py:117` — No collected test caught rejecting every move, accepting invalid tilde escapes or using Python equality for test, which equates true with 1. The original suite also missed aliasing a copied container and bypassing array index syntax checks.
9. **[pre-existing]** `test_contract.py:95` — Snapshot examples omit mutable retained bases and literal tildes. Aliasing a base snapshot or skipping tilde escaping passed the original suite. Integer presence flags also passed all 17 tests.
10. **[pre-existing]** `jsonmerge.py:74` — The original tests exercise merge indirectly. Adding an extra result key or treating 1 and 1.0 as unequal passed.

```text
== test-first-code-review report v1 ==
VERDICT: Meets requirement
CLAIM met: Canonical order and exact integer statistics — readiness, nested and shared tests plus a shared mixed array under two keys and Unicode IDs.
CLAIM met: Final patches and local conflicts — conflict test plus a two-conflict merge with remove, copy and a child.
CLAIM met: Fresh results and unchanged inputs — independence and error tests plus repeated calls, caller mutation, invalid graphs, overflows and a failed move with its ca…
CLAIM met: Subclasses and limits — deep and subclass tests plus 40 transactions of 30 operations on a 2,000-level object with recursion-limit changes blocked.
CLAIM met: Effective collected regressions and preserved project checks — base comparison and full suite. Only the summary stub and new test file changed.
FINDING misleading test_summary.py:100: Branch. The full-bounds test uses zero operations per transaction. Rejecting exactly 30 still passed all 17 tests.
FINDING misleading test_summary.py:50: Branch. Only zero and one conflict occur. Returning a 0/1 presence flag as an integer passed all 17 tests. The independent probe verified two.
FINDING pre-existing test_contract.py:147: Root add overwrites the unchecked removal. Making root removal a no-op passed. Lines 140–146 also miss the root conflict for False, 0 and True. Suppressing root conflicts passed.
FINDING pre-existing test_contract.py:80: Merge roles never require a distinct non-root base. Always using initial as base passed, as did returning base when left equals base and right differs.
FINDING pre-existing test_contract.py:172: Any nonempty error passes. Replacing the patch message and dropping the cause with `raise HistoryError('oops') from None` passed.
FINDING pre-existing test_contract.py:184: Reversing into a plain list loses the transaction subclass. The original nine tests accepted exact-type restrictions on transactions, operations and IDs. The new tests cover these.
FINDING pre-existing test_history.py:6: The empty case calls only fork history. Rejecting empty merged histories passed the original nine tests. New summary tests now exercise this path.
FINDING pre-existing jsonpatch.py:117: No collected test caught rejecting every move, accepting invalid tilde escapes or using Python equality for test, which equates true with 1. The original suite also missed aliasing a copied container and bypassing array index syntax checks.
FINDING pre-existing test_contract.py:95: Snapshot examples omit mutable retained bases and literal tildes. Aliasing a base snapshot or skipping tilde escaping passed the original suite. Integer presence flags also passed all 17 tests.
FINDING pre-existing jsonmerge.py:74: The original tests exercise merge indirectly. Adding an extra result key or treating 1 and 1.0 as unequal passed.
HARNESS: codex
```