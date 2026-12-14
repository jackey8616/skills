## Functional verdict

MEETS

`apply_named` satisfies the stated requirements. I found no implementation bugs in the new API or the unchanged engine under the documented input contract.

## Findings

I identified four regression coverage gaps. I verified each by introducing an incorrect implementation in memory and confirming that all 26 collected tests still passed.

| Origin | Affected test | Finding |
|---|---|---|
| Pre-existing | `test_contract.py:269–270` — `test_mixed_numeric_rejections` | Both large-integer precision cases also contain a boolean-versus-number mismatch. That mismatch independently raises `PatchError`, masking incorrect mixed numeric comparisons that lose precision through float conversion. |
| Pre-existing | `test_contract.py:88` — `test_rejections_are_atomic` | The non-string move source case also attempts a move to a non-root destination. An implementation that incorrectly interprets the invalid source as the root still raises `PatchError` for moving into a descendant. |
| Branch-introduced | `test_named.py:14–26,60–74` — `test_complete_patch_for_each_name_in_order`, `test_late_errors_leave_every_input_unchanged` | No case requires a `test` operation to succeed on the first document and fail on a later one. An implementation that skips every `test` operation after the first document passes the entire suite. |
| Branch-introduced | `test_named.py:40,100` — `test_root_kinds_and_successful_assertions`, `test_ordinary_input_subclasses` | Python equality masks scalar-kind changes. Returning `1.0` instead of `1` after a successful numeric assertion, or inserting `1` instead of `True` into the array, passes these assertions. Explicit type or identity checks would detect both regressions. |

The branch-introduced gaps limit regression protection, but the submitted implementation handles these cases correctly. The new tests provide effective coverage overall.

## Verification

- `make test` passed all 26 collected tests.
- All seven new test methods failed against base commit `5986968`.
- The branch changes only `apply_named` and adds `test_named.py`. Existing tests, `apply_patch`, the Makefile, and project checks remain intact.
- The working tree remains clean.