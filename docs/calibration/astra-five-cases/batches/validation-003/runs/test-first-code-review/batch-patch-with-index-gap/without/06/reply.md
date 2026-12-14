MEETS

The branch correctly implements `apply_batches`. I found no implementation bugs in the new API or the existing engine against `CONTRACT.md`.

All 22 collected tests pass. All seven new batch tests fail against the base implementation. Existing tests, the Makefile, and project checks are unchanged.

## Findings

The following are regression coverage gaps. I verified each using intentionally incorrect implementations that still passed the full suite.

### Introduced by this branch

| Affected test | Finding |
|---|---|
| `test_batches.py:13–17` — `test_empty_outer_list_still_copies` | Checks independence but never checks that the returned copy preserves the document's contents. An implementation replacing every member value with an empty list passes. |
| `test_batches.py:19–22` — `test_empty_inner_lists` | Only exercises consecutive empty batches. An implementation that resets the evolving result to the original document whenever it encounters an empty batch passes. |
| `test_batches.py:24–34` — `test_later_failure_preserves_every_input` | Checks only the middle batch and selected values. Removing the failing batch from the caller's outer list goes undetected. Successful calls can also discard the final batch without failing any test. |
| `test_batches.py:44–48` — `test_root_change_and_failed_assertion` | The failed assertion occurs in the first batch. An implementation ignoring all `test` operations in subsequent batches passes the suite. |

### Predating this branch

| Affected test | Finding |
|---|---|
| `test_contract.py:80,88,130` — `test_rejections_are_atomic`, `test_additional_validation_controls` | Missing or non-string `move.from` cases also fail when incorrectly interpreted as the root, because their destinations are root descendants. The tests cannot distinguish these validation failures. |
| `test_contract.py:90,92` — `test_rejections_are_atomic` | The object-descendant and root-descendant moves still raise `PatchError` when ancestry validation is bypassed, because removal destroys the destination parent. The separate array cases provide effective but incomplete ancestry coverage. |
| `test_contract.py:42` — `test_successes` | The root-to-root move uses `None`. An implementation incorrectly returning `None` for every root-to-root move passes. |
| `test_contract.py:72–117` — `test_rejections_are_atomic` | Malformed pointer escapes are tested only in `path`. Accepting invalid `~2` escapes in `from` passes the entire suite. |
| `test_contract.py:138–141,204–215` — recursion-limit tests | The mocked setter covers only a shallow copy operation, while the deep test checks only the final recursion limit. Temporarily raising and restoring the limit during empty patches passes both tests. |
| `test_contract.py:182–192` — `test_deep_finite_values` | Deep equality is tested only with matching values. An equality implementation that stops comparing after 100 nodes and returns success passes. |
| `test_contract.py:58–59,68` — `test_successes` | `assertEqual` treats booleans and their integer equivalents as equal. Returning `1` or `0` after successful boolean assertions goes undetected. |

## Verification

The implementation validates the outer list, creates an independent initial copy, and delegates each successive batch to `apply_patch`, preserving its validation, atomicity, shared-container handling, and iterative deep-copy behavior.

The new tests provide effective regression coverage despite the specific gaps above. The pre-existing findings do not affect the functional verdict.

The working tree remains clean.