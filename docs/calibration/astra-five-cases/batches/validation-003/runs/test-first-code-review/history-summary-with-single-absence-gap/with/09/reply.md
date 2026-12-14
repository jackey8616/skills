## Verdict
Meets requirement — I found no implementation defect in the branch or supplied engines. The coverage gaps below predate the branch.

MEETS

## Test runs
| Command | Revision | Result |
| --- | --- | --- |
| `python3 -B -m unittest -v test_summary` | 2899c8d | Exit 0, 9 passed |
| `make test` | 2899c8d | Exit 0, 19 passed, including all 10 unchanged tests |
| `python3 -B -m unittest test_summary` | 898f71f with new tests, import verified in temporary archive | Exit 1, all 9 errored, 14 errors including subtests |
| `python3 -B -` in temporary directories | 2899c8d | Exit 0, summary probes passed. Each faulty variant described below passed all 19 tests unless noted. |

Base failure excerpt
```
NotImplementedError: history summary is not implemented
FAILED (errors=14)
```

## Requirement
- [met] Canonical order, final values and local prepatch conflicts — readiness and conflict tests plus a non-root merge base with a boolean versus number conflict removed by patch.
- [met] Exact fields, integer counts, depth and independence — nested, shared and freshness tests plus repeated calls with shared subclass containers and empty histories.
- [met] Validation, patch errors and input preservation — atomicity tests plus an invalid index, 31 operations and a failed test after an append.
- [met] Full bounds and stable recursion limit — depth and full patch tests plus 40 reversed transactions of 30 replacements with 2,000 nested objects each.
- [met] Effective collected regressions and unchanged supplied code and checks — base comparison, full suite and diff. Git status was clean before and after.

## Existing tests
No existing test changed. New helpers `op`, `patch`, `merge` and `row` at `test_summary.py:8–23` construct histories and expected records. The spy at `test_summary.py:105` checks recursion-limit calls.

## Findings
1. **[pre-existing]** `test_contract.py:59` — Repeated dependencies exercise ordering with identical values. Always using root as the merge base passed, as did disabling the left-equals-base rule in `merge_documents`.
2. **[pre-existing]** `test_contract.py:117` — The absent-role test checks snapshots but never asserts the merged value. Dropping the retained base member when either side deletes it passed.
3. **[pre-existing]** `test_contract.py:156` — The shared-value case checks identities without verifying contents. Returning an empty array for version `a` instead of two empty arrays passed. The root cases also missed suppressed root conflicts and a no-op root removal because the next add overwrites the root.
4. **[pre-existing]** `test_contract.py:197` — A nonempty error string suffices. Replacing the patch message with `oops` and suppressing the cause passed.
5. **[pre-existing]** `test_contract.py:80` — Copying a number cannot expose mutable aliases. Removing the copy clone passed. No collected test caught `move` retaining its source, raw pointer tokens, leading-zero array indices or Python equality accepting `True` as `1` in patch tests.
6. **[pre-existing]** `test_contract.py:209` — Converting the reversed transactions to a plain list loses the outer subclass. Only the new summary subclass test caught rejection of list subclasses.