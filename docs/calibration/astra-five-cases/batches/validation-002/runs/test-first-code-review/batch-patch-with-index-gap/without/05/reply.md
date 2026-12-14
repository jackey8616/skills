## Functional verdict

MEETS

`apply_batches` satisfies the requested behavior. It starts with an independent copy, applies batches sequentially, and preserves the existing engine’s validation, error propagation, and support for deeply nested and shared inputs.

I found no implementation bugs in either the branch or the existing engine against `CONTRACT.md`. I did find regression coverage gaps, confirmed by testing deliberately incorrect implementations in memory.

## Findings

### Introduced by this branch

| Affected test | Finding |
|---|---|
| `Batches.test_successive_batches` | Every successful inner batch contains only one operation. An implementation that executes only the first operation of each batch passes the entire suite. |
| `Batches.test_later_failure_preserves_every_input` | The test checks only the middle batch directly. An implementation that clears the failing batch before propagating `PatchError` passes. |
| `Batches.test_rejects_outer_and_inner_shapes` | It checks invalid batch containers but never malformed operations inside a valid batch. Silently filtering out non-dictionary operations passes all tests. |

### Pre-existing

| Affected test | Finding |
|---|---|
| `Contract.test_rejections_are_atomic`, `test_contract.py:92` | The root-to-descendant move raises `PatchError` even without the ancestry guard because removing the root leaves a scalar parent. Disabling the root ancestry check passes the suite. |
| `Contract.test_additional_validation_controls`, `test_contract.py:126` | The missing-`op` case targets a nonexistent member. Incorrectly defaulting a missing operation to `remove`, `replace`, or `test` still produces the expected exception. |
| `Contract.test_rejections_are_atomic`, `test_contract.py:88` | The non-string `from` case also fails if the engine incorrectly interprets it as the root. The suite does not independently establish source-pointer validation. |
| `Contract.test_rejections_are_atomic`, `test_contract.py:104` | Object equality lacks strict-subset cases. Replacing exact key-set equality with subset comparison passes the suite. |
| `Contract.test_invalid_array_indexes` and `Contract.test_rejections_are_atomic` | Non-ASCII digits are tested only in the first position. Accepting Unicode digits after an ASCII leading digit passes the suite. |
| `Contract.test_successes` and `Contract.test_additional_validation_controls` | Numeric equality lacks a successful floating-point document comparison. An implementation rejecting every comparison whose actual value is a float passes. |
| `Contract.test_recursion_limit_is_not_touched` and `Contract.test_recursion_limit_preserved` | The mocked check exercises shallow input, while the deep check examines only the final limit. Temporarily raising and restoring the recursion limit for deep inputs passes both. |

These coverage gaps do not invalidate the functional verdict.

## Verification

- `make test` collected and passed all **22 tests**.
- All **seven new batch tests** failed against `main` with `NotImplementedError`.
- An additional 2,000-level nested, multi-operation batch check passed.
- Existing tests, `Makefile`, and project checks are unchanged from `main`.
- The working tree remains clean.