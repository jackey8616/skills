MEETS

The new `apply_in_place` implementation satisfies the functional requirement. I found no implementation bugs in the branch or the existing engine under the documented contract.

## Findings

| Origin | Affected test | Finding |
|---|---|---|
| Pre-existing | `test_required_move_source`, `test_additional_validation_controls`, `test_rejections_are_atomic` | Missing `from` validation for move is ineffective. An implementation that defaults an absent `from` to the root still passes every test because the destinations trigger descendant rejection. A missing-source move targeting `""` would expose this defect. |
| Pre-existing | `test_invalid_array_indexes`, `test_rejections_are_atomic` | The index tests permit an incorrect parser that accepts non-ASCII digits after an ASCII leading digit. They also permit rejection of all valid indexes above 9. |
| Pre-existing | `test_successes`, `test_extra_engine_controls` | No successful copy targeting the document root is exercised. An implementation that returns `None` for every root-destination copy passes the suite. |
| Introduced by branch | `test_object_commit_and_nested_external_references`, `test_empty_patches_and_shared_occurrences` | Dictionary equality ignores insertion order. Reversing the committed object’s member order relative to `apply_patch` passes every test. |
| Introduced by branch | `test_invalid_roots_and_operation_shapes` | Subclass checks exercise only empty patches and root identity. An implementation that silently skips every update on dict/list subclasses passes. The malformed-operations checks also miss replacement of nested containers with equal copies. |
| Introduced by branch | `test_late_error_and_final_kind_mismatch_are_atomic` | The new tests exercise a failed `test` operation but never a successful one. An implementation that rejects every patch containing `test` passes. |

These are regression coverage gaps, not observed implementation failures. I verified them using in-memory implementation mutations.

## Verification

- All 25 collected tests pass with `make test`.
- All seven new tests fail against the base implementation.
- Existing tests, Makefile and project checks are unchanged.
- The working tree remains clean.