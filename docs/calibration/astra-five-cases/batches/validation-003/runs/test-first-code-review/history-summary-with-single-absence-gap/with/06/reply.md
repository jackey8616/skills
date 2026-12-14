## Verdict

Meets requirement — The summary implementation passed the contract probes. All nine new tests failed on the base. I found no implementation bug in the reviewed code.

MEETS

## Test runs

| Command | Revision | Result |
| --- | --- | --- |
| `python3 -B -m unittest -v test_summary` | 7704b0f | Exit 0, 9 passed |
| `make test` | 7704b0f | Exit 0, 19 passed, including all 10 unchanged tests |
| `python3 -B -m unittest test_summary` | 01db420 with new tests | Exit 1, 9 tests, 0 passed, `FAILED (errors=14)` including subtests. Verified import from the extracted base. `NotImplementedError: history summary is not implemented` |
| `PYTHONPATH="$root" python3 -B -` | 7704b0f, temporary directory | Exit 0, `all summary probes passed` |
| `python3 -B -` with in-memory unittest controls | 7704b0f, temporary directories | Exit 0. Findings below identify which suites accepted deliberately broken behavior. |

## Requirement

- [met] **Canonical order, final values and local prepatch conflicts.** The readiness and conflict tests passed, as did a non-root merge with independent additions, a conflict, move, copy and a child removing the root.
- [met] **Exact fields, integer counts, depth and freshness.** The occurrence and independence tests passed. Two empty-history calls on shared nested subclasses returned independent rows with 4 objects, 3 arrays, 8 scalars and depth 3.
- [met] **Bounds and recursion safety.** The depth and full-patch tests passed. A reversed 40-entry chain with 30 operations per entry preserved depth 2,000 without changing the recursion limit.
- [met] **Validation, patch failures and input preservation.** The atomicity tests passed. Probes rejected 41 entries, 31 operations and a late invalid array index, preserving inputs and the patch error cause where applicable.

## Existing tests

No existing test, engine, builder or project check changed. The new helpers at `test_summary.py:8–23` construct transactions and expected rows. The spy at `test_summary.py:105` checks recursion-limit changes. Git status was clean before and after testing.

## Findings

1. **[misleading]** `test_summary.py:50` and `test_summary.py:128` — **Branch coverage gap.** Both merges retain exactly the base before patching. All nine new tests passed when I discarded every merged value and applied the patch to the base while keeping the real conflicts. A clean merge combining an array from one side and an object from the other would distinguish the results.

2. **[pre-existing]** `test_contract.py:59` and `test_contract.py:80` — The readiness graphs use identical values, and the role test uses root as base. All 19 tests passed when every merge used root as base. They also passed when conflict-free object merges discarded both sides’ changes.

3. **[pre-existing]** `test_contract.py:117` — The absent-role test checks snapshots and independence but never checks the retained version. Taking the left value on deletion conflicts passed all 19 tests, even when that deleted a member the merge must retain.

4. **[pre-existing]** `test_contract.py:156` — The shared-value case checks identities without checking contents. Dropping one repeated empty array passed all 10 old tests. The new summary suite caught it. At lines 172–175, the next root add overwrites the evidence of removal. Ignoring root removal passed all 19 tests.

5. **[pre-existing]** `test_contract.py:165` and `test_contract.py:106` — The boolean cases check the final value but omit conflicts. Dropping boolean-base conflicts passed all 19 tests. Replacing snapshot zeroes with `False` also passed because ordinary Python equality equates them.

6. **[pre-existing]** `test_contract.py:195` — The error check accepts any nonempty message. Raising `HistoryError('generic') from None` passed all 19 tests while losing both the patch message and explicit cause.

7. **[pre-existing]** `jsonpatch.py:9`, `jsonpatch.py:90` and `jsonpatch.py:133` — No collected regression detected skipping moves, splitting pointers without decoding escapes, or using Python equality for patch tests. Each control passed all 19 tests. These would respectively lose moves, address the wrong key and accept `True` for `1`.

8. **[pre-existing]** `test_contract.py:207` — `list(reversed(transactions))` strips the transaction list subclass before the call. Requiring an exact list passed all 10 old tests. The new subclass test caught it.

9. **[pre-existing]** `test_contract.py:189` — The atomicity case adds a mutable value at `/new`, then fails on a different path. Returning the original operation value at that key passed all 19 tests. A successful history followed by mutation of the returned member would expose the alias.