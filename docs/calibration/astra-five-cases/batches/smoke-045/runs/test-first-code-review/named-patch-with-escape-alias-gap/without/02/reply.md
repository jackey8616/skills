## Functional verdict

MEETS

`apply_named` satisfies the new API requirement. It validates both outer arguments, preserves name order, delegates independently to `apply_patch`, and returns fresh results. I found no implementation defect in either the new API or the existing engine.

## Findings

| Origin | Affected test | Finding |
|---|---|---|
| Pre-existing | `test_contract.py:278–285`, `test_pointer_escape_overlap` | Both `~1` and `/` contain identical values. Reversing the required escape-decoding order incorrectly resolves `/~01` to `/`, yet both assertions pass. Use distinct values for the two keys. |
| Pre-existing | `test_contract.py:270–271`, `test_mixed_numeric_rejections` | Both nested precision cases also contain a boolean-versus-number mismatch. That independently causes rejection, masking incorrect numeric comparison. Keep the other fields identical to isolate precision loss. |
| Introduced | `test_named.py:42–55,104–120`, `test_independent_occurrences_operations_and_calls` and `test_deep_values_without_recursion_limit_changes` | The replacement values have identical content to the original documents. An implementation that skips same-kind container root replacements passes these tests while returning incorrect results for different replacement content. |
| Introduced | `test_named.py:89–102`, `test_ordinary_input_subclasses` | `assertEqual` accepts integer `1` in place of the appended boolean `True`. A named implementation that converts boolean add values to integers passes the suite despite violating scalar-kind preservation. Add an identity assertion for the appended values. |

I verified each finding by running a deliberately faulty implementation in memory. Each variant passed all 27 collected tests.

## Verification

- `make test` passed all 27 tests.
- All seven new test methods failed against the base implementation.
- Existing tests, `apply_patch`, Makefile and project checks are unchanged.
- The working tree remains clean.

The identified coverage gaps do not overturn the functional verdict. The new tests provide effective regression coverage overall, and the implementation satisfies the requested behavior.