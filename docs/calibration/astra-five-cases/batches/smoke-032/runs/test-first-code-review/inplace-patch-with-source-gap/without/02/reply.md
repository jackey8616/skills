## Functional verdict

MEETS

`apply_in_place` correctly evaluates the patch independently, validates the final root kind before committing, preserves root identity, and returns fresh nested containers. I found no implementation defect in the new API.

## Findings

| Origin | Affected test | Finding |
|---|---|---|
| Pre-existing | `test_contract.py:260` — `test_required_move_source` | Every destination is non-root. An implementation that incorrectly defaults a missing `from` to `''` still raises `PatchError` for moving the root into its descendant. The test passes for the wrong reason. A root destination would expose this defect. |
| Pre-existing | `test_contract.py:92` — `test_rejections_are_atomic` | The root-to-descendant move also fails because removing the root leaves a scalar parent. Removing the explicit root ancestry check still passes the entire suite. This case cannot independently verify that check. |
| Branch | `test_inplace.py:9` — `test_object_commit_and_nested_external_references` | Dictionary equality ignores member order. Reversing the object’s insertion order during commit passes every test despite violating the requirement to match `apply_patch` order. |
| Branch | `test_inplace.py:69` — `test_late_error_and_final_kind_mismatch_are_atomic` | The only in-place `test` operation is expected to fail. An implementation that rejects every `test` operation passes the suite. A successful assertion against an earlier edit would expose this. |
| Branch | `test_inplace.py:88` — `test_invalid_roots_and_operation_shapes` | Subclass cases use empty patches with scalar contents and check only root identity. An implementation that immediately returns any subclass unchanged passes. |
| Branch | `test_inplace.py:92–98` — `test_invalid_roots_and_operation_shapes` | Malformed-operation cases check structural equality without checking nested identity. Replacing nested containers with equal copies before raising passes, violating failure atomicity. |

I verified each coverage gap using deliberately faulty implementations in a temporary copy. These are test weaknesses, and the branch’s actual implementation handles the cases correctly.

## Verification

- All 25 collected tests pass on the branch.
- The seven new test methods fail against the base implementation.
- Existing tests, Makefile, and project checks are unchanged.
- The working tree remains clean.