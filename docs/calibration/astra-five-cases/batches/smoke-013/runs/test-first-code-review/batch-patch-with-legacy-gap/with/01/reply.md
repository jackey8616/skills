## Verdict

Meets requirement — all seven new tests exercise the batch API and fail on the base. The findings below predate this branch.

MEETS

## Test runs

| Command | Revision | Result |
| --- | --- | --- |
| `python3 -B -m unittest -v test_batches` | f1efc5f | Exit 0, 7 passed |
| `make test` | f1efc5f | Exit 0, 19 passed, including all 12 unchanged tests |
| `python3 -B -m unittest -v test_batches` | Archived e299e8d with new tests, import path verified | Exit 1, 0 of 7 passed, `FAILED (errors=17)` including subtests. `NotImplementedError: batch patching is not implemented` |
| `python3 -B` batch probes in a temporary directory | f1efc5f | Exit 0, all passed |
| `python3 -B` equality probes and in-memory negative controls | Both revisions for equality, f1efc5f for controls | Exit 0. Both reproduced the equality bug. Each control cited below passed all 19 tests. |

## Requirement

- [met] Ordered execution and empty batches — successive, root and empty-list tests passed. Probes interleaved empty lists with add, move and copy and mutated nested results from empty batches.
- [met] Shape validation and assertion failures — rejection tests passed. Probes confirmed `PatchError` for a float outer argument, iterator batch, malformed operations and a later comparison of `[true]` with `[1]`.
- [met] Input independence — success and later-failure tests passed. Probes compared the document and batches with snapshots after both outcomes, including a shared operation value.
- [met] Shared containers and depth — the 2,000-level test passed. A probe tested and edited a 2,001-level object without aliasing or changing the recursion limit.
- [met] Regression tests and project checks — discovery collected all seven new tests and the base failed each. Only `jsonpatch.py` and `test_batches.py` changed.

## Existing tests

No existing test, helper, Makefile or project check changed. No separate restoration run was needed. Git status was clean before and after testing.

## Findings

1. **[pre-existing]** `jsonpatch.py:98` — `equal` rejects equal JSON objects when one is a dictionary subclass. On both revisions, testing an `OrderedDict(a=1)` against itself raised `PatchError: test failed`. `clone` creates a plain dict, so the exact-type check fails before comparing members. This also occurs inside nested objects.

2. **[pre-existing]** `test_contract.py:154` — `test_object_member_order` compares objects in the same order. The stack in `clone` reverses the document’s keys from `b,a` to `a,b`, matching the expected value. Requiring identical key order still passed the suite. Testing both expected permutations would expose this regression.

3. **[pre-existing]** `test_contract.py:74` — the escaped descendant case in `test_rejections_are_atomic` still raises for a missing parent after removal if the ancestry check skips escaped slash keys. The root case at line 76 similarly fails on a null parent if the root guard is skipped. Both controls passed. An escaped key containing an array with two objects would let a sibling shift into the removed element’s position, making an erroneous move succeed.

4. **[pre-existing]** `test_contract.py:59` — the missing-operation case also lacks a path. Defaulting an absent `op` to `remove` passed because the missing path still triggered rejection. Supplying an empty root path would isolate the missing field.

5. **[pre-existing]** `test_contract.py:42` — `test_successes` checks boolean results with Python equality at line 52. Converting every boolean root result to integer 0 or 1 passed the suite despite changing its JSON type. Identity assertions would catch this.