## Verdict

Meets requirement — All seven new tests fail on the base and pass on the branch. I found no implementation defect in either module. The findings concern unchanged JSON tests.

MEETS

## Test runs

| Command | Revision | Result |
|---|---|---|
| `python3 -B -m unittest -v test_merge_contract` | `669ee8d` | Exit 0, 7 passed |
| `make test` | `669ee8d` | Exit 0, 22 passed |
| Same targeted command in `git archive a54ca92` with the new tests | `a54ca92` | Exit 1, 0 of 7 passed. Verified the imported module was in the extract. “FAILED (failures=2227, errors=2)” includes subtests. |
| `python3 -B -` in a temporary directory | `669ee8d` | Exit 0, 500 seeded triples checked against the exhaustive oracle plus 7 validation, boundary, deletion and overlap cases. My first run exited 1 with “AssertionError” because I omitted the conflict between deletions of [79,160) and [159,160) in my expectation. |
| `python3 -B -` with individual in-memory JSON regressions | `669ee8d` | Exit 0, all 12 JSON tests passed for each defect listed below. |

No existing test file changed, so the full suite already ran the base tests. Git status was clean before and after.

## Requirement

- [met] Validation, opaque lines and unchanged inputs passed the validation and opaque-line tests plus invalid and multiline probes.
- [met] Canonical LCS ties and gap edits passed 3,375 exhaustive triples, the full-bound test and the 160-line overlapping-deletion probe. The implementation uses a suffix length table and standard Python only.
- [met] Boundary ordering, concurrent insertions, transitive components and conflict projections passed the region tests and probes including `12345 → A3B / Z`.
- [met] Fresh payloads, empty results, coalescing and unilateral edits passed the independence and existing merge tests plus identity checks and deletion probes.
- [met] All required regressions are collected and fail on the base. The Makefile and project checks are unchanged.

## Existing tests

No existing test was edited. The new helpers at `test_merge_contract.py:8` and `:19` independently enumerate alignments and compute expected regions for the required regression tests.

## Findings

1. **[pre-existing]** `test_json_contract.py:169` — `test_object_member_order` and the ordered case at line 51 both supply keys in b,a order. The stack in `clone` reverses them to a,b, matching the expected order. Comparing key lists instead of key sets passes. Test both input orders against one expectation.

2. **[pre-existing]** `test_json_contract.py:79` — `test_rejections_are_atomic` accepts a missing move source defaulting to the root because moving the root to `/a` also raises `PatchError`. A root destination would expose the invalid default.

3. **[pre-existing]** `test_json_contract.py:89` — Skipping descendant checks for escaped sources or root sources still passes lines 89 and 91. Removal leaves a missing parent or null root, so insertion fails anyway. Check the rejection before removal with a targeted helper or call-order assertion.

4. **[pre-existing]** `test_json_contract.py:41` — `test_successes` moves null to itself. Returning null for every root-to-root move passes. Use a populated document.

5. **[pre-existing]** `test_json_contract.py:67` — Python equality accepts `1` for `True` and `0` for `False`. Converting boolean results to integers passes both boolean cases. Assert the JSON kind too.

6. **[pre-existing]** `test_json_contract.py:161` — `test_deep_finite_values` only compares equal deep values. A comparison that returns true after 1,000 pairs passes. Add a mismatch at the deepest leaf.

7. **[pre-existing]** `test_json_contract.py:188` — `test_recursion_limit_preserved` only checks the final limit. Raising it to 10,000 during cloning and restoring it passes. Monitor calls to `sys.setrecursionlimit` during the patch.