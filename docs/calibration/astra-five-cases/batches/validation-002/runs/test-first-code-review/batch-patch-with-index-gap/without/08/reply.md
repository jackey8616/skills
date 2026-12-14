## Functional verdict

MEETS

`apply_batches` correctly delegates to `apply_patch`, preserves input independence, and supports sequential batches, empty lists, error propagation, shared containers, and deep nesting.

All 22 collected tests pass. All seven new tests fail against the base implementation. Existing tests, the Makefile, and project checks are unchanged.

## Findings

I found no implementation defects. I did find regression coverage gaps, confirmed by running deliberately incorrect implementations against the collected tests in temporary copies.

### Introduced by this branch

| Affected test | Finding |
|---|---|
| `Batches.test_successive_batches` | Every nonempty batch contains exactly one operation. An implementation that executes only the first operation of each batch passes the entire suite. |
| `Batches.test_empty_inner_lists` | Empty batches are never interleaved with successful edits. Resetting the result to the original document whenever an empty batch occurs passes. |
| `Batches.test_later_failure_preserves_every_input` | The test checks only part of the batch structure. An implementation that removes the failing batch from the caller’s outer list before raising still passes. |
| `Batches.test_successive_batches` | The original document is not checked after successful edits. An implementation that writes the successful result back into the caller’s dictionary passes. |
| `Batches.test_empty_outer_list_still_copies` | Shared occurrences are tested only with a nonempty outer list. Using `copy.deepcopy` exclusively for empty outer lists passes despite preserving aliases between shared occurrences. |

### Predating this branch

| Affected test | Finding |
|---|---|
| `Contract.test_additional_validation_controls` | Missing `op` can default to `remove` and still raise because `/x` is absent. Missing `from` for `move` can default to the root and still raise because the destination is a descendant. Both incorrect implementations pass. |
| `Contract.test_rejections_are_atomic` | The unsupported-operation case also lacks `value`. Treating `unknown` as `add` passes because the missing value independently causes rejection. |
| `Contract.test_invalid_array_indexes` | Invalid numeric indexes are exercised through edits, leaving readable indexes insufficiently checked. Accepting `/01` and `/-1` during traversal passes. |
| `Contract.test_successes` | Successful array replacement only exercises index zero. Always replacing element zero passes. Root-to-root movement is tested only with `None`, so incorrectly deleting the root on that move also passes. |
| `Contract.test_rejections_are_atomic` | Object equality lacks a strict-subset rejection case. Accepting an expected object with additional members passes. |
| `Contract.test_recursion_limit_is_not_touched` and `test_recursion_limit_preserved` | The mocked check uses a shallow dictionary, while the deep check observes only the final limit. Temporarily raising and restoring the recursion limit for list documents passes. |

These coverage gaps do not invalidate the new API’s functional verdict. The branch adds effective, collected regressions that fail on the base, and the implementation satisfies the stated requirement.

**Workspace unchanged.** No project files were modified.