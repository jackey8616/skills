## Verdict

MEETS

The branch satisfies the `apply_named` requirement. I found three pre-existing regression test gaps and no implementation defects in either the branch or the unchanged engine.

## Test runs

| Command | Revision | Result |
| --- | --- | --- |
| `python3 -B -m unittest -v test_named` | `5165d7b` | Exit 0, 7 passed |
| `make test` | `5165d7b` | Exit 0, 27 passed, including all 20 unchanged tests |
| `python3 -B -m unittest -v test_named` | Archived `cf8ad79` with new tests | Exit 1, all 7 errored, `FAILED (errors=15)` including subtests |
| `python3 -B -` | Working tree, temporary directory | Exit 0, independent API probes passed |
| `python3 -B -` | Three separate in-memory engine mutations | Exit 0, all 27 tests passed against each faulty variant |

The base run confirmed that the imported module came from the temporary archive and raised `NotImplementedError: named patching is not implemented`.

## Requirement

- **[met] Outer validation and empty mappings.** Tests and additional probes covered invalid argument shapes, non-string names, fresh empty results and skipped malformed operations.
- **[met] Complete ordered patching, scalar kinds and subclasses.** Additional probes exercised Unicode and empty names, escaped keys, ordered mappings and nested floats.
- **[met] Container independence and atomic failure.** Probes checked every container across four results and verified unchanged inputs after a final operation or third document failed.
- **[met] Deep nesting without recursion-limit changes.** Additional probes tested and replaced a leaf through 2,002 alternating containers with recursion-limit changes blocked.
- **[met] Effective collected regression tests.** All seven new tests passed on the branch and failed on the base. The existing engine, Makefile and project checks remain intact.

## Existing tests

No existing test was edited, renamed or removed. The new operation helper, subclasses and recursion-limit spy in `test_named.py` support the requested behavior.

## Findings

1. **[pre-existing] `test_contract.py:278` — `test_pointer_escape_overlap` cannot detect incorrect escape decoding order.**

   Both candidate keys, `~1` and `/`, contain identical values in both test cases. Consequently, resolving `/~01` to the wrong key produces the expected result.

   I reversed the decoding order in memory. All 27 tests still passed, while a distinguishing probe copied `9` instead of `7` when the two keys held different values.

   Give the candidate keys distinct values to make this regression test effective.

2. **[pre-existing] `test_contract.py:270–271` — `test_mixed_numeric_rejections` masks nested precision errors.**

   Both nested cases combine a large-integer versus float mismatch with a boolean versus number mismatch. The latter independently causes rejection, masking incorrect numeric comparisons.

   An in-memory variant that rounded nested numbers to floats passed all 27 tests while incorrectly considering `[2**53 + 1, True]` equal to `[float(2**53), True]`.

   Keep the boolean fields identical to isolate nested numeric precision.

3. **[pre-existing] `test_contract.py:108–109` — `test_rejections_are_atomic` does not effectively test whitespace rejection in array indexes.**

   The test exercises `/ 1` against a two-element array. The index length guard independently rejects that two-character token, even when the parser incorrectly permits leading whitespace.

   A whitespace-accepting parser passed all 27 tests and incorrectly removed index 1 from a ten-element array.

   Use a longer array or include the whitespace case in `test_invalid_array_indexes`.

All three findings concern unchanged tests. None affects the functional verdict for the new API.

**Workspace integrity:** Git status was clean before and after testing. No project files were changed.