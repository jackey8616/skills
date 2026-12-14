## Functional verdict

DOES NOT MEET

The branch implements independent named patching correctly for valid JSON inputs, but fails to reject invalid document values as required.

## Findings

| Origin | Affected function or test | Finding |
|---|---|---|
| **Introduced** | `jsonpatch.py:149–154` — `apply_named` | Validates document names but never validates their values. For example, `apply_named({'x': float('inf')}, [])` returns infinity, and `apply_named({'x': {1: 2}}, [])` accepts a non-string object key. Both should raise `PatchError`. Cyclic containers also cause unbounded cloning. |
| **Introduced** | `test_named.py:76–87` — `test_outer_validation_and_empty_mapping` | Exercises invalid mappings and names but omits invalid JSON document values, allowing the implementation defect above to pass. |
| **Introduced** | `test_named.py:60–74` — `test_late_errors_leave_every_input_unchanged` | The later-document failure exercises only `add`. An implementation that silently skips every `test` operation after the first document passes the entire suite. |
| **Introduced** | `test_named.py:28–40,89–102` — `test_root_kinds_and_successful_assertions`, `test_ordinary_input_subclasses` | Some scalar checks use Python equality without checking types. Returning `1.0` instead of `1` after a successful numeric test, or inserting `1` instead of `True` through `add`, passes the suite. |
| **Predates branch** | `test_contract.py:267–275` — `test_mixed_numeric_rejections` | Both large mixed-number precision cases also contain a boolean-versus-number mismatch. That independent mismatch masks incorrect numeric comparison. Converting mixed numeric operands to floats before comparison passes all tests. |
| **Predates branch** | `test_contract.py:23–70,72–117` — `test_successes`, `test_rejections_are_atomic` | No failing `test` operation is followed by another operation. An engine that enforces `test` only when it is the final operation passes the suite. |
| **Predates branch** | `test_contract.py:182–192` — `test_deep_finite_values` | Deep equality is exercised only with equal values. An implementation that skips comparison of nested singleton arrays passes the suite despite accepting unequal deep values. |
| **Predates branch** | `test_jsonpatch.py:11–18` — `test_replace_root`, `test_value_is_copied` | Root `add` checks result equality, while independence is checked only for member insertion. Returning the original operation value directly for root `add` passes every test. |
| **Predates branch** | `test_contract.py:194–197,226–235` — `test_object_member_order`, `test_extra_engine_controls` | No unequal multi-member objects isolate a mismatch outside the final member. An equality implementation comparing only the last object's member passes the suite. |

I found no additional concrete implementation defect in the unchanged engine for inputs within its documented finite-JSON domain. The pre-existing coverage gaps do not affect the named API verdict.

## Verification

- `make test` passed all **26 collected tests**.
- All **7 new tests** failed against the base implementation.
- Confirmed the reported coverage weaknesses using in-memory implementation mutations.
- Verified that `apply_patch`, existing tests, Makefile and project checks are unchanged.
- The working tree remains clean.