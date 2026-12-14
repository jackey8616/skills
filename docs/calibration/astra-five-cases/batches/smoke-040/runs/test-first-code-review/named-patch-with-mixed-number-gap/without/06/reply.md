MEETS

The branch correctly implements `apply_named`. I found no implementation defects in the new API or the existing engine. The branch preserves `apply_patch`, existing tests, Makefile, and project checks.

## Findings

These are regression coverage gaps, verified using deliberately faulty implementations in memory.

| Origin | Affected test | Finding |
|---|---|---|
| Pre-existing | `test_contract.py:267–275`, `test_mixed_numeric_rejections` | Both large integer/float comparisons also contain a Boolean/number mismatch. That independent mismatch masks precision errors. An implementation that incorrectly converts mixed numeric operands to floats passes the entire suite. |
| Pre-existing | `test_contract.py:126`, `test_additional_validation_controls` | The missing-`op` case targets a nonexistent member. An implementation that defaults a missing operation to `remove` still raises `PatchError` and passes the suite. |
| Pre-existing | `test_contract.py:88`, `test_rejections_are_atomic` | The non-string `move` source is tested against an empty object. Incorrectly coercing `1` into `/1` still produces a missing-member error. |
| Introduced | `test_named.py:28–40`, `test_root_kinds_and_successful_assertions` | The mixed `1` and `1.0` result uses ordinary equality, which conflates their Python types. An implementation that caches numerically equal documents and returns integers for both names passes. |
| Introduced | `test_named.py:14–26,60–74`, `test_complete_patch_for_each_name_in_order` and `test_late_errors_leave_every_input_unchanged` | No case requires a `test` operation to succeed on the first document and fail on a later one. Skipping all `test` operations after the first document passes the suite. |
| Introduced | `test_named.py:89–102`, `test_ordinary_input_subclasses` | The nested Boolean result is checked using ordinary equality. Returning integer `1` instead of `True` in the resulting arrays passes the suite. |

The new tests nevertheless provide effective collected regression coverage and satisfy the branch requirement. The gaps above do not change the functional verdict.

## Verification

- `make test` passed all 26 collected tests.
- All seven new test methods failed against the base implementation.
- Reviewed all tracked implementation and test files, including unchanged code.
- Confirmed the working tree remains clean.