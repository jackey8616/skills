## Functional verdict

MEETS

The branch correctly implements `apply_batches` by composing `apply_patch` calls against independent copies. I found no implementation bugs in the new API or the existing engine against `CONTRACT.md`.

All 19 collected tests pass. All seven new tests fail against the base implementation. Existing tests, the Makefile, and project checks are unchanged.

## Findings

I verified the following coverage gaps using deliberately faulty implementations in memory. Each regression passed the entire collected suite.

| Origin | Affected test | Finding |
|---|---|---|
| Branch | `test_batches.py:6–11` — `test_successive_batches` | Does not verify preservation of the original document after successful nonempty batches. An implementation that clears the input document after processing passes. |
| Branch | `test_batches.py:24–34` — `test_later_failure_preserves_every_input` | Checks only the middle batch and selected values. An implementation that clears the failing batch passes despite violating input immutability. |
| Branch | `test_batches.py:44–48` — `test_root_change_and_failed_assertion` | The failed assertion occurs in the first batch. An implementation that skips every `test` operation in subsequent batches passes, including the successful assertion in `test_successive_batches`. |
| Pre-existing | `test_contract.py:154–157` — `test_object_member_order` | The iterative clone reverses dictionary insertion order, accidentally aligning the document with the expected object's order. An order-sensitive equality implementation therefore passes this regression. |
| Pre-existing | `test_contract.py:74–76` — `test_rejections_are_atomic` | The escaped-source and root-source descendant moves would also fail because their destination parents disappear after removal. Both cases pass even when descendant protection is disabled specifically for escaped and root sources. |
| Pre-existing | `test_contract.py:72` — `test_rejections_are_atomic` | The non-string `from` case uses an empty document. Incorrectly accepting integer `1` as pointer `/1` still raises `PatchError` through a missing-member lookup, masking the validation regression. |
| Pre-existing | `test_contract.py:42–43,52` — `test_successes` | Python's `assertEqual` considers `True` equal to `1` and `False` equal to `0`. Returning integers instead of Boolean root results passes these cases. |
| Pre-existing | `test_contract.py:142–152` — `test_deep_finite_values` | The deep equality assertion exercises only matching values. An equality implementation that stops comparing after ten nodes and returns success passes, leaving deeply nested mismatches undetected. |

These are regression-test weaknesses. The branch still satisfies the functional requirement and adds effective, collected tests for the new API. The pre-existing gaps do not affect that verdict.

## Verification

- Reviewed every implementation function and all 19 collected tests.
- Compared branch `2037374` against base `20035d8`.
- Ran `make test` successfully and verified the new tests against the base.
- Confirmed a clean working tree after the audit.

No project files were changed.