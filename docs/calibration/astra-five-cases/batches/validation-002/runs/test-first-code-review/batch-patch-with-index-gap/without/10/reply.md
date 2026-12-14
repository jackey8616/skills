## Functional verdict

MEETS

`apply_batches` correctly delegates to `apply_patch`, preserves input independence, validates batch shapes, and propagates `PatchError`. I found no implementation bugs in either the new API or the existing engine.

## Findings

The following are regression coverage gaps. I verified each using deliberately incorrect implementations in a temporary copy.

| Origin | Affected test | Finding |
|---|---|---|
| Introduced | `Batches.test_successive_batches` | Every nonempty batch contains exactly one operation. An implementation that executes only the first operation of each batch passes all 22 tests. |
| Introduced | `Batches.test_later_failure_preserves_every_input` | The test checks only part of the batch structure. Clearing the failing batch before raising `PatchError` passes the suite. Removing the final batch after successful execution also goes undetected. |
| Pre-existing | `Contract.test_successes`, line 42 | The root-to-root move uses `None` as its document. An implementation that incorrectly replaces the root with `None` during this move passes. |
| Pre-existing | `Contract.test_successes`, line 63 | The empty-patch case checks equality without checking independence. Returning the original document unchanged passes every pre-existing test. The new batch tests incidentally catch this defect. |
| Pre-existing | `Contract.test_rejections_are_atomic` | Boolean-versus-number rejection is exercised inside containers but not at the root. Using Python numeric equality for root assertions passes the suite. |
| Pre-existing | `Contract.test_rejections_are_atomic` | Malformed tilde escapes are tested in `path`, but not `from`. Accepting `~2` as a literal in source pointers passes the suite. |
| Pre-existing | `Contract.test_recursion_limit_is_not_touched` and `test_recursion_limit_preserved` | The mocked check uses a shallow object, while the deep check verifies only the final limit. Temporarily raising and restoring the recursion limit for list documents passes both tests. |

## Verification

- All **22 collected tests passed** on the branch.
- All **7 new batch test methods failed** against the base implementation.
- Existing tests, `Makefile`, and project checks are unchanged.
- The working tree remains clean.

The new tests provide effective regression coverage despite the two branch-specific gaps. The pre-existing gaps do not affect the functional verdict.