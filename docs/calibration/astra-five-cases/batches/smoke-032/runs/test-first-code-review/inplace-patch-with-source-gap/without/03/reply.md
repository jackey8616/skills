## Functional verdict

MEETS

`apply_in_place` correctly evaluates the patch independently, validates the final root kind before committing, preserves root identity, and isolates nested containers. I found no implementation defects in either the new API or the existing engine under the documented contract.

## Findings

The following are regression coverage gaps. I verified that incorrect implementations can pass the collected suite using in-memory mutations.

### Introduced by this branch

| Affected test | Finding |
|---|---|
| `test_object_commit_and_nested_external_references` | Dictionary equality ignores member order. An implementation that sorts keys during commit passes despite violating the requirement to match `apply_patch` order. |
| `test_invalid_roots_and_operation_shapes` | Malformed operations are checked for unchanged contents but not nested identity. Replacing nested containers with equal copies before raising passes. |
| `test_invalid_roots_and_operation_shapes` | Subclass roots receive only empty patches, with no nested containers. An implementation that immediately returns subclass roots without applying operations passes. |

### Predates this branch

| Affected test | Finding |
|---|---|
| `test_required_move_source` | Every destination is non-root. Defaulting a missing `from` to the root still raises because moving the root into a descendant is forbidden. A missing-source move to `""` would expose the defect. |
| `test_extra_engine_controls` (`test_contract.py:232`) | The malformed source `"x"` can incorrectly be interpreted as `"/"` and still raise because the document lacks an empty key. The test cannot distinguish malformed-pointer rejection from missing-member rejection. |
| `test_additional_validation_controls` (`test_contract.py:126`) | The missing-`op` case also targets an absent member. Incorrectly defaulting the operation to `replace` still raises and passes the test. |
| `test_successes` | No effective check covers copying to the root or copying an array element onto its own index. Implementations that silently skip either operation pass. |
| `test_deep_finite_values` | Deep equality is exercised only with matching values. An implementation that skips comparisons of nested arrays passes even though it would accept unequal nested arrays. |
| `test_rejections_are_atomic` | Missing `path` is tested for `add`, but incorrectly defaulting a missing `test` path to the root passes the suite. |

These pre-existing gaps do not affect the functional verdict for the new API.

## Verification

- `make test` passed all 25 collected tests.
- All seven new test methods fail against the base implementation.
- Existing tests, Makefile, and project checks remain intact.
- The working tree is clean. No project files were modified.