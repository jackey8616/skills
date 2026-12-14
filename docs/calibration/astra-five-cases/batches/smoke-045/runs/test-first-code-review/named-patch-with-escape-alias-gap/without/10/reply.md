## Functional verdict

MEETS

`apply_named` satisfies the stated requirements. It validates both outer arguments, preserves name order, independently applies the complete patch to each document, and propagates `PatchError` without exposing partial results. I found no implementation defects in either the new API or the existing engine.

## Findings

All findings below are regression-test coverage gaps. I verified that the corresponding deliberately incorrect implementations still pass all 27 collected tests.

| Origin | Affected test | Finding |
|---|---|---|
| **Pre-existing** | `test_contract.py:278–285` — `test_pointer_escape_overlap` | Both `~1` and `/` keys contain identical values. Reversing the required escape-decoding order therefore passes both assertions. Use distinct sentinel values. |
| **Pre-existing** | `test_contract.py:266–276` — `test_mixed_numeric_rejections` | Both nested precision-boundary cases also contain a boolean-versus-number mismatch. That independently causes rejection, masking incorrect nested numeric comparisons that round large integers through `float`. |
| **Branch-introduced** | `test_named.py:14–40,60–74` — `test_complete_patch_for_each_name_in_order`, `test_root_kinds_and_successful_assertions`, `test_late_errors_leave_every_input_unchanged` | No case requires a `test` operation to succeed on the first document and fail on a later one. An implementation that skips every `test` after the first document passes the suite. |
| **Branch-introduced** | `test_named.py:28–40` — `test_root_kinds_and_successful_assertions` | The mixed numeric assertion uses Python equality, which treats `1` and `1.0` as equal. The test also never checks independence of successful root `test` results. Returning the operation's expected value directly can pass while changing scalar types or exposing shared containers. |
| **Branch-introduced** | `test_named.py:89–102` — `test_ordinary_input_subclasses` | The nested `True` result is checked only through `assertEqual`. Converting boolean `add` values to integers passes because Python considers `True == 1`. |
| **Branch-introduced** | `test_named.py:42–58,104–120` — `test_independent_occurrences_operations_and_calls`, `test_deep_values_without_recursion_limit_changes` | Root replacement fixtures have the same content as their original documents. Skipping root replacements whenever the original and replacement are containers of the same type passes the suite. Distinguishable replacement content would expose this. |

## Verification

- Reviewed all implementation code and all 27 collected tests against `CONTRACT.md`.
- `make test` passed all 27 tests.
- All seven new test methods failed against the base implementation's stub.
- Confirmed that `apply_patch`, existing tests, `Makefile`, and project checks are unchanged.
- Ran verification and mutation checks in a temporary copy. The project remains unchanged.

The new tests provide effective regression coverage despite the identified gaps. The pre-existing findings do not affect the named API verdict.