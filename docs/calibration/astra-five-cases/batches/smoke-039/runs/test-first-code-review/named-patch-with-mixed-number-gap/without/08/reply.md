## Findings

| Origin | Location | Finding |
|---|---|---|
| **Introduced** | `jsonpatch.py:149–154` — `apply_named` | Validates document names but never validates document values. I confirmed that nonfinite floats, nested tuples, sets and objects with integer keys are accepted and returned. These invalid documents must raise `PatchError`. |
| **Introduced** | `test_named.py:76–87` — `test_outer_validation_and_empty_mapping` | Invalid-document cases cover outer types and names only. No case exercises invalid document values, allowing the implementation bug above to pass. |
| **Introduced** | `test_named.py:28–40` — `test_root_kinds_and_successful_assertions` | The mixed integer/float assertion uses Python equality, which equates `1` and `1.0`. A modified implementation that converts the float to an integer in mixed results passed all 26 tests. |
| **Introduced** | `test_named.py:28–40,60–74` | Named-document tests do not distinguish JSON equality from Python equality for boolean/number comparisons. I verified that using Python equality exclusively in the named execution path passes the entire suite. |
| **Predates branch** | `test_contract.py:267–275` — `test_mixed_numeric_rejections` | Both large-integer precision cases also contain an independent boolean/number mismatch. That mismatch masks incorrect numeric comparison. A modified engine that converts mixed numeric types to floats passed all 26 tests. |
| **Predates branch** | `test_contract.py:232` — `test_extra_engine_controls` | The malformed copy source `"x"` can fail because the incorrectly decoded source is absent. A modified copy parser that blindly discards the first character instead of validating the leading slash passed the entire suite. |

## Functional verdict

DOES NOT MEET

The branch fails the explicit finite-JSON document validation requirement. The pre-existing coverage weaknesses do not contribute to this verdict.

For valid inputs, the implementation correctly delegates independently to `apply_patch`, preserves name order, and inherits the engine's iterative cloning and atomic error handling.

## Verification

- Reviewed the complete implementation and all 26 collected tests, including unchanged code.
- All 26 tests passed on the branch.
- All seven new test methods exercised the missing implementation on the base and failed.
- Confirmed `apply_patch`, existing tests, Makefile and project checks are unchanged.
- Ran verification and mutation experiments in temporary copies. The project remains unchanged.