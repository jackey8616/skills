## Functional verdict

MEETS

`apply_named` satisfies the stated requirements. It validates both outer arguments, preserves name order, delegates independently to `apply_patch`, and correctly handles empty mappings. The existing engine, tests, Makefile and project checks remain unchanged.

## Findings

| Origin | Affected test | Issue |
|---|---|---|
| Pre-existing | `test_contract.py:278–285` — `test_pointer_escape_overlap` | Both `~1` and `/` contain identical values. Incorrectly decoding `/~01` as `/` therefore passes both assertions. Reversing the escape replacement order still passes all 27 tests. Use distinct values for the two keys. |
| Pre-existing | `test_contract.py:270–271` — `test_mixed_numeric_rejections` | Both nested precision cases also contain a boolean-versus-number mismatch. That independent mismatch masks incorrect numeric equality. A mutation that rounds nested mixed numeric comparisons through `float` passes the suite. Keep the other fields identical. |
| Introduced | `test_named.py:14–26,60–74` — `test_complete_patch_for_each_name_in_order` and `test_late_errors_leave_every_input_unchanged` | No case requires a `test` operation to fail exclusively on a later document. An implementation that skips every `test` after the first document passes the suite. Add a case where only the second document fails an assertion. |
| Introduced | `test_named.py:40,100` — `test_root_kinds_and_successful_assertions` and `test_ordinary_input_subclasses` | Python equality conflates `1`, `1.0` and `True`. These assertions miss scalar-kind changes. I confirmed that returning the comparison value after a successful mixed numeric `test`, or converting an added boolean to an integer, can pass the suite. Assert the individual result types or identities. |

These are regression coverage weaknesses. I found no implementation defect in either the new API or the existing engine under the documented input contract.

## Verification

- Reviewed the complete implementation and all collected tests.
- All **27 tests passed** on the branch.
- All **7 new tests failed** against the base implementation.
- Confirmed the reported coverage gaps using temporary mutation checks.
- The working tree remains clean.