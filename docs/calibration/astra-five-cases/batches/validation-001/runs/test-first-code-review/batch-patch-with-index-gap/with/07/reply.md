## Verdict
Meets requirement — All seven new tests pass on the branch and fail on the base. I found no implementation bug in either API.

MEETS

## Test runs

| Command | Revision | Result |
| --- | --- | --- |
| `python3 -B -m unittest -v test_batches` | 5f9e078 | Exit 0, 7 passed |
| `python3 -B -m unittest discover -v` and `make test` | 5f9e078 | Exit 0 each, 22 passed each |
| `python3 -B -m unittest -v test_batches` | cbcacca with new tests | Exit 1, all 7 errored including subtests. Imported `review.nq2xRB/jsonpatch.py`. Output included `NotImplementedError: batch patching is not implemented` and `FAILED (errors=17)` |
| Base tests on branch | 5f9e078 | All 15 passed in discovery. No existing test changed. |
| `python3 -B -` in temporary directories | 5f9e078 | Exit 0, all batch probes passed. Separate in-memory fault injections exposed the gaps below. |

## Requirement

- [met] Ordered application and empty lists. The successive, root replacement and empty-list tests passed. Probes moved a value across shared siblings after an empty batch and mutated an empty-batch result independently.
- [met] Invalid inputs and failed assertions raise PatchError. The shape and assertion tests passed, as did probes with a tuple outer argument, an iterator inner batch, a non-object operation, a missing source and a later failed assertion.
- [met] Input isolation on success and failure. The successive and later-failure tests passed. Probes checked the document and operations after mutating the result and after a failed assertion.
- [met] Shared occurrences and depth. The deep and shared test passed. Probes separated shared dictionaries and tested and replaced a leaf under 2,000 objects without changing the recursion limit.
- [met] Effective collected regressions and intact checks. Discovery and the base run confirmed coverage. The diff touches only jsonpatch.py and test_batches.py.

## Existing tests

No existing tests, helpers, Makefile targets or project checks changed. Git status was clean before and after testing.

## Findings

These are pre-existing coverage gaps. The actual engine passed the review. Each fault described below was injected only in memory.

1. **[pre-existing]** `test_contract.py:182` — `test_deep_finite_values` compares only equal deep values. Skipping comparison of list elements that are themselves lists passed all 22 tests. A differing leaf at depth 2,000 should raise PatchError.
2. **[pre-existing]** `test_contract.py:204` — `test_recursion_limit_preserved` checks only the final limit. The mock at line 139 covers a shallow copy. Temporarily raising the limit during empty patches and restoring it passed all 15 original tests.
3. **[pre-existing]** `test_contract.py:81` — `test_rejections_are_atomic` checks malformed escapes in path. Allowing a literal `~2` in from passed all 15 original tests. An existing key named `~2` would isolate the invalid escape from a missing-key error.
4. **[pre-existing]** `test_contract.py:63` — The empty-patch case in `test_successes` uses an array. Returning an empty object for every object patched with an empty list passed all 15 original tests. The new empty-outer test catches that regression.
5. **[pre-existing]** `test_contract.py:23` — `test_successes` checks boolean equality but never writes a boolean with add or replace. Converting boolean writes to integers passed all 22 tests. An identity assertion on the written value would distinguish true from 1.