## Verdict

Meets requirement — I found no implementation defect in the branch or the supplied engines.

MEETS

## Findings

The following coverage gaps were confirmed through temporary, in-memory fault injections. None requires changing the functional verdict.

### Introduced by this branch

1. **[misleading]** `test_summary.py:100` — `test_deep_values_and_full_transaction_bounds` sends 40 empty patches. Rejecting exactly 30 operations in `history_summary` left all 17 tests green. The independent probe confirmed the real API accepts 30.

2. **[misleading]** `test_summary.py:50` — The conflict test checks timing and inheritance, but its only merge has one conflict. Capping counts at one or returning booleans for transaction conflict counts passed all 17 tests. Line 48 checks types only on root.

### Pre-existing findings

3. **[pre-existing]** `test_contract.py:147` — The root removal result is never checked. The next root add overwrites it. Returning the original document on root removal passed all 17 tests.

4. **[pre-existing]** `test_contract.py:135` — The shared-value case checks container identities without checking the returned contents. Replacing every transaction value equal to `[[], []]` with `[]` passed.

5. **[pre-existing]** `test_contract.py:172` — A nonempty error string cannot establish that the patch message or cause survived. Raising `HistoryError('generic') from None` passed.

6. **[pre-existing]** `test_contract.py:184` — Converting the reversed transactions to a plain list loses the outer subclass. The old contract tests accepted a wrapper rejecting all list subclasses. The new summary test exercises this indirectly.

7. **[pre-existing]** `test_contract.py:105` — Dictionary equality accepts integer presence flags. Both `present=0` for absence and `present=1` for presence passed the snapshot assertions.

8. **[pre-existing]** `test_contract.py:145` — The boolean merge cases check only the retained value. Dropping the root conflict for `(False, 0, True)` passed. The suite also accepted choosing base whenever left alone equals base, losing right-only changes.

9. **[pre-existing]** `jsonpatch.py:133` and `jsonpatch.py:141` — No collected test caught rejecting every move or replacing JSON test equality with Python equality, which accepts `True == 1`.

## Test runs

| Command | Revision | Result |
|---|---|---|
| `python3 -B -m unittest -v test_summary` | `0df9299` | Exit 0, 8 passed |
| `make test` | `0df9299` | Exit 0, 17 passed |
| `python3 -B -m unittest test_summary` | `f015bed` archive, verified local import | Exit 1, all 8 errored, 13 errors including subtests |
| `python3 -B -` summary and engine probes in temporary directories | `0df9299` | Exit 0, all assertions passed |
| `python3 -B -` in-memory fault injections with unittest | `0df9299` | Exit 0, 17 tests per control. The faults listed above escaped detection. Truncating patches to one operation triggered one failure. |

Base failure excerpt:

```text
NotImplementedError: history summary is not implemented
Ran 8 tests in 0.001s
FAILED (errors=13)
```

No existing tests changed, so the full suite ran the base tests unchanged. Both `git status --porcelain` checks were clean.

## Requirement

- **[met]** Canonical evaluation, final patches and local conflicts — readiness and conflict tests plus a two-conflict merge with root replacement, append and an empty-name child.
- **[met]** Exact fields, integer counts, depth and independence — nested, shared and repeated-call tests plus shared mixed arrays, deepest empty objects and separate calls with and without transactions.
- **[met]** Bounds, subclasses and recursion limit — depth and subclass tests plus a reversed 40-entry chain with 30 operations each and depth-2,000 replacements.
- **[met]** Errors and input preservation — atomicity tests plus cycles, mixed dependencies, both exceeded limits and failure after replacement.
- **[met]** Effective collected regressions and preserved project checks — all eight new tests failed on base. Only the summary function and new test module changed.

## Existing tests

No existing test was edited. The new helpers at `test_summary.py:8–23` construct operations, transactions and expected rows. The spy at line 105 checks recursion-limit changes.

**The project remains unchanged.**