## Functional verdict

MEETS

`apply_named` satisfies the stated requirements. It validates both outer arguments, preserves name order, delegates independently to `apply_patch`, and correctly handles empty mappings. I found no implementation bugs in either the new API or the existing engine.

## Findings

| Origin | Affected test | Issue |
|---|---|---|
| Pre-existing | `test_contract.py:278–285` — `test_pointer_escape_overlap` | Both `~1` and `/` contain identical values. Consequently, incorrectly decoding `/~01` as `/` passes both assertions. I verified that reversing the escape replacement order still passes all 27 tests. |
| Pre-existing | `test_contract.py:270–271` — `test_mixed_numeric_rejections` | Both nested cases contain a numeric mismatch **and** a boolean-versus-number mismatch. Either mismatch independently causes rejection, masking incorrect nested numeric comparison. |
| Introduced by branch | `test_named.py:39` — `test_root_kinds_and_successful_assertions` | The mixed integer/float assertion uses `assertEqual`, which cannot distinguish `1` from `1.0`. I verified that an incorrect implementation replacing both documents with the successful root test’s expected value passes all 27 tests. Explicit type assertions would detect this regression. |

The new test weakness is a coverage gap. The actual implementation preserves scalar types correctly, and the new tests provide effective regression coverage overall.

## Verification

- All 27 collected tests pass under `make test`.
- All seven new tests fail against the base implementation.
- Existing implementation, tests, Makefile and project checks remain intact.
- Mutation checks ran in memory. The working tree remains clean.