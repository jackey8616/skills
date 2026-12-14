## Functional verdict

MEETS

`apply_many` correctly validates both arguments and applies the existing engine independently to each document. I found no implementation bugs in either the branch or the unchanged engine against `CONTRACT.md`.

## Findings

The following are regression coverage gaps. I confirmed each by testing incorrect implementations that still passed all 24 collected tests.

| Origin | Affected test | Finding |
|---|---|---|
| Branch | `Many.test_empty_documents_and_argument_shapes` | Uses a valid operation with a missing target. An implementation that validates malformed operations on an empty batch still passes. Test `apply_many([], [None]) == []`. |
| Branch | `Many.test_later_failure_is_atomic` | No successful batch exercises `remove`. An implementation that always rejects batches containing `remove` passes. |
| Branch | `Many.test_assertions_in_every_document` | Only the second document fails an assertion. Skipping valid assertions on the first document passes. Reverse the document order to expose this. |
| Branch | `Many.test_operation_values_and_root_results` | The root `add` assertion accepts `[1, 1]` instead of `[True, True]` because Python equates booleans and integers. |
| Pre-existing | `Contract.test_numeric_equality` | All unequal numeric pairs remain unequal after integer truncation. An implementation comparing `int(a) == int(b)` passes. Include `1.25` versus `1.75`. |
| Pre-existing | `Contract.test_invalid_array_indexes`, `Contract.test_rejections_are_atomic` | Non-ASCII digits are only tested in the first position. An index parser accepting mixed digits such as `/1١` passes. |
| Pre-existing | `Contract.test_rejections_are_atomic`, `Contract.test_extra_engine_controls` | Array inequality cases do not detect comparison of only the final element. For example, `[1, 2]` versus `[9, 2]` should fail. |
| Pre-existing | `Contract.test_rejections_are_atomic` | Malformed tilde escapes are tested in `path` but not `from`. A permissive source-pointer decoder passes. |
| Pre-existing | `Contract.test_successes`, `Contract.test_rejections_are_atomic` | No failing assertion follows a successful edit. An engine that skips every `test` after the first operation passes. |

## Verification

- Branch `make test` — **24 passed**.
- Base implementation with branch tests — **all seven new tests failed** with `NotImplementedError`.
- Existing tests, Makefile, and project checks are unchanged.
- `git diff --check main` passed. The working tree remains clean.

The new regression suite is effective against the missing API despite the identified gaps. The pre-existing findings do not affect the functional verdict.