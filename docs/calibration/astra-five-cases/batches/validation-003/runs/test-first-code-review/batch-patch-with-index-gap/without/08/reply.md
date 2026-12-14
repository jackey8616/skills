## Functional verdict

MEETS

`apply_batches` correctly delegates each batch to `apply_patch`, preserves input independence, handles empty lists, and propagates `PatchError`. I found no implementation defect against the documented contract.

## Findings

The following are regression coverage gaps. I verified each by introducing an incorrect implementation in a temporary copy and confirming that all 22 collected tests still passed.

### Introduced by this branch

| Affected test | Finding |
|---|---|
| `Batches.test_successive_batches` | Every nonempty batch contains exactly one operation. An implementation that executes only the first operation of each batch passes the entire suite. |
| `Batches.test_empty_inner_lists` | Only consecutive empty batches are tested. An implementation that resets the accumulated result to the original document whenever it encounters an empty batch passes. |
| `Batches.test_later_failure_preserves_every_input` | The test checks only selected inputs. Clearing the failing batch or removing it from the outer list before propagating `PatchError` goes undetected. |

### Predating this branch

| Affected test | Finding |
|---|---|
| `Contract.test_rejections_are_atomic`, `Contract.test_additional_validation_controls` | Missing or non-string `move` sources are tested with destinations that would also reject a root move. Incorrectly treating those sources as the root still passes. |
| `Contract.test_invalid_array_indexes`, `Contract.test_rejections_are_atomic` | Non-ASCII digits are tested only as standalone indexes. An incorrect index pattern using `[1-9]\d*` accepts mixed indexes such as `/1١` and passes every test. |
| `Contract.test_object_member_order`, `Contract.test_rejections_are_atomic` | Object equality lacks strict-subset and strict-superset rejection cases. Replacing key-set equality with either one-way subset comparison passes. |
| `Contract.test_deep_finite_values` | Deep equality is exercised only with matching values. An implementation that skips comparison of nested arrays passes even though it would accept unequal deep documents. |
| `Contract.test_recursion_limit_is_not_touched`, `Contract.test_recursion_limit_preserved` | The mocked check uses shallow input, while the deep check examines only the final recursion limit. Temporarily raising and restoring the limit during empty patches passes both tests. |

## Verification

- All 22 collected tests passed on the branch.
- All seven new batch test methods failed against base commit `48d3912`.
- Existing tests, `Makefile`, and project checks are unchanged.
- The working tree remains clean.

The coverage gaps do not invalidate the functional verdict. The new tests provide effective regression coverage for the batch API, and the implementation satisfies the stated requirements.