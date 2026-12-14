## Findings

| Origin | Affected test | Issue |
|---|---|---|
| Pre-existing | `test_contract.py:278–285` — `test_pointer_escape_overlap` | Both `~1` and `/` contain identical values. Incorrectly decoding `/~01` as `/` instead of `~1` passes both assertions. I confirmed that reversing the escape replacement order still passes all 27 tests. |
| Pre-existing | `test_contract.py:270–271` — `test_mixed_numeric_rejections` | Both nested precision cases also contain a boolean-versus-number mismatch. That mismatch independently raises `PatchError`, masking incorrect numeric comparisons. I confirmed that rounding nested numbers through `float` still passes the suite. |
| Introduced | `test_named.py:40` — `test_root_kinds_and_successful_assertions` | The mixed `1` and `1.0` assertion uses Python equality, which cannot distinguish those types. I confirmed that converting the float result to an integer when another document contains an integer still passes all tests. Assert each returned type explicitly. |

I found no implementation bugs in `apply_named` or the existing engine against the stated contract.

## Functional verdict

MEETS

The implementation validates both outer arguments, preserves name order, delegates independently to `apply_patch`, and correctly handles empty mappings, deep nesting, isolation and error propagation. The new tests provide effective regression coverage despite the specific assertion gap above.

## Verification

- All 27 collected tests pass with `make test`.
- All seven new tests fail against the base implementation.
- The existing engine, existing tests, Makefile and project checks are unchanged.
- The working tree remains clean.