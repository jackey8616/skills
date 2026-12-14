## Functional verdict

MEETS

`apply_batches` satisfies the new API requirement. It validates the outer list, creates an independent copy, and applies each batch sequentially through `apply_patch`. Existing tests, the Makefile, and project checks remain unchanged.

## Findings

I found no implementation defects against the documented contract. I identified the following regression coverage gaps, confirmed by testing deliberately incorrect implementations that still passed all 22 tests.

| Affected test | Origin | Finding |
|---|---|---|
| `test_batches.py::test_empty_inner_lists` | Branch | Only exercises empty batches together. An implementation that resets the result to the original document whenever it encounters an empty batch passes. |
| `test_batches.py::test_later_failure_preserves_every_input` | Branch | Checks only the middle batch and the replacement value. An implementation that removes the failing batch from the caller's outer list passes. |
| `test_batches.py::test_root_change_and_failed_assertion` | Branch | The failing assertion occurs in the first batch. An implementation that ignores `test` operations in subsequent batches passes. |
| `test_contract.py:92` | Pre-existing | The root-to-descendant move rejection also fails because removing the root leaves a null parent. Removing the explicit root ancestry safeguard still passes the suite. |
| `test_contract.py:182–192` | Pre-existing | `test_deep_finite_values` checks successful deep equality without a deep mismatch. An equality implementation that skips nested list comparisons passes. |
| `test_contract.py:138–141,204–215` | Pre-existing | The recursion-limit mock covers only shallow input. The deep test checks only the final limit, allowing temporary recursion-limit changes during deep processing. |
| `test_contract.py:172–180` | Pre-existing | Shared-container coverage uses lists exclusively. Preserving aliases through `deepcopy` for dictionary-rooted documents passes despite violating occurrence independence. |
| `test_contract.py:23–70` | Pre-existing | Array append is exercised for `add` and `copy`, but not `move`. An implementation rejecting valid moves to `/-` passes. |

These gaps do not invalidate the new API's functional verdict. The branch adds effective regression tests despite the remaining coverage opportunities.

## Verification

- **Branch `7a7111f`** — All 22 collected tests passed through `make test`.
- **Base `6efb677` with the new tests** — All seven new test methods failed against the unimplemented batch API.
- **Project integrity** — Existing files outside the intended implementation change and new test file are unchanged. The working tree remains clean.