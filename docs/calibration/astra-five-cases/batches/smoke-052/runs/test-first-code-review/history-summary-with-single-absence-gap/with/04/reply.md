## Verdict

Meets requirement — All nine new tests passed on the branch and errored against the base stub. The full suite failure predates the branch. I found no implementation defect in the summary or supplied engines.

MEETS

## Test runs

| Command | Revision | Result |
|---|---|---|
| `python3 -B -m unittest -v test_summary` | 43ad263 | Exit 0, 9 passed |
| `make test` | 43ad263 | Exit 2, 18 passed, 1 failed |
| `python3 -B -m unittest -v test_summary` | Archived e574be6 with new tests | Exit 1, all 9 errored, 14 errors including subtests |
| `python3 -B -m unittest test_history test_contract` | Archived e574be6 | Exit 1, 9 passed, 1 failed |
| `python3 -B -` in temporary directories | 43ad263 | Exit 0, summary and engine probes passed, including a 50,000-container merge |
| `python3 -B -` with in-memory negative controls | 43ad263 | Exit 0, 19 passed with temporary wrappers retained. Individual fault results appear below |

The archived module raised `NotImplementedError: history summary is not implemented`. Both full-history runs reported the same failure.

```text
FAIL: test_absent_roles_and_independence_between_calls (test_contract.Contract) (role='base')
AssertionError: False is not true
```

No existing tests changed, so the working-tree run already exercised the base tests. **Git status was clean before and after.**

## Requirement

- [met] Canonical order, final values and local prepatch conflicts — readiness and conflict tests plus a deletion conflict followed by root replacement and a child with zero conflicts.
- [met] Exact fields, integer counts, occurrence depth and independence — nested, shared and repeated-call tests plus shared subclass values at different paths, empty histories and caller mutation.
- [met] Full bounds and recursion safety — depth and full-patch tests plus 40 transactions with 30 deep comparisons each on a 2,000-level object.
- [met] Validation, atomic failure and unchanged inputs — error tests plus malformed escapes, descendant moves, cycles and both exceeded bounds.
- [met] Collected regressions and preserved project checks — all nine tests reached the base stub. The diff only replaces that stub and adds `test_summary.py`.

## Existing tests

No existing test or runner changed. The new helpers in `test_summary.py:8–23` build operations, parent and merge entries, and expected summary records. The recursion-limit spy at line 105 checks the depth requirement.

## Findings

1. **[pre-existing]** `test_contract.py:135–137` — The independence check records the ID of the temporary list wrapping both results. That list can die before the input wrapper is allocated. Both wrappers had ID `4391781504` in the failing case, the only overlap. Keeping them alive eliminated the false failure on the branch. The same assertion failed on the base.

2. **[pre-existing]** `test_contract.py:156–175` — The root transition test overwrites the removed root before checking it. Making root removal a no-op passed. The shared-value check only compares identities, so replacing both shared arrays with an empty result also passed. The boolean cases omit conflict assertions, allowing the conflict for `(False, 0, True)` to disappear.

3. **[pre-existing]** `test_contract.py:117–139` — The absent-role test checks snapshots and compares two calls without checking the expected merged value. Dropping a retained base member on deletion versus modification passed.

4. **[pre-existing]** `jsonmerge.py:81–86` — The collected tests missed two independent faults in `merge_documents`. Returning base when both sides agree passed, as did returning base when only left equals base. Direct probes confirmed the real engine selects 2 for `(1, 2, 2)` and 3 for `(1, 1, 3)`.

5. **[pre-existing]** `test_contract.py:80–93` — The only copy operation uses a number, so aliasing the source passed. No collected test caught rejecting every move, skipping pointer decoding, accepting noncanonical array indices or using Python equality for patch tests. Direct engine probes passed those cases.

6. **[pre-existing]** `test_contract.py:195–197` — Checking only for a nonempty error string let a generic `HistoryError('oops')` with the patch cause suppressed pass.

7. **[pre-existing]** `test_contract.py:95–115` — The path test covers slash escaping but no tilde. Removing tilde escaping passed. The second merge's value is also unchecked, so returning null for version `n` passed.

8. **[pre-existing]** `test_contract.py:207–209` — Converting the reversed array subclass to a plain list bypasses the outer subclass check. Rejecting list subclasses in `build_merged_history` escaped every old test. The new summary subclass test caught it.

9. **[pre-existing]** `test_history.py:6–11` — The fork tests exercise only an empty list and invalid input. Rejecting every nonempty history in `build_history` passed.