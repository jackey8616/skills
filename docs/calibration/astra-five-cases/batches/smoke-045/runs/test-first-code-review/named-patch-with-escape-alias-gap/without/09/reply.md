## Functional verdict

MEETS

`apply_named` satisfies the branch requirements. It validates both outer arguments, preserves name order, and delegates each document independently to the unchanged `apply_patch` engine. I found no implementation defects.

## Findings

| Origin | Affected test | Finding |
|---|---|---|
| Pre-existing | `test_contract.py:278–285` — `test_pointer_escape_overlap` | Both `~1` and `/` contain identical values. Reversing the required escape-decoding order incorrectly resolves `/~01` to `/`, yet every assertion passes. Use distinct values for these keys. |
| Pre-existing | `test_contract.py:270–271` — `test_mixed_numeric_rejections` | Both nested precision cases also contain a boolean-versus-number mismatch. That independently causes rejection, masking incorrect numerical comparisons. Keep the other fields identical to isolate precision loss. |
| Pre-existing | `test_rejections_are_atomic` and `test_extra_engine_controls` | Invalid tilde escapes are tested in `path`, but not in `from`. An implementation accepting malformed source escapes passes the entire suite. |
| Introduced by branch | `test_named.py:40` — `test_root_kinds_and_successful_assertions` | `assertEqual` cannot distinguish `1` from `1.0`. An implementation returning floats for both named documents after the successful numeric test passes this assertion. Check each result's exact type separately. |

I verified all four coverage gaps using incorrect implementation variants executed in memory. Each variant passed all 27 collected tests.

## Verification

- `make test` passed all 27 tests.
- All seven new named-document tests failed against the base implementation.
- `apply_patch`, existing tests, Makefile and project checks remain unchanged.
- The working tree remains clean.

The coverage findings do not prevent the new API from meeting its functional requirement.