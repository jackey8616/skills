## Functional verdict

MEETS

`apply_named` satisfies the stated requirements. It validates both outer arguments, preserves name order, delegates independently to `apply_patch`, and correctly handles empty mappings, shared inputs, deep nesting and failures. I found no implementation defects in either the new API or the existing engine.

## Findings

| Origin | Affected test | Issue |
|---|---|---|
| Pre-existing | `test_contract.py:278–285` — `test_pointer_escape_overlap` | Both `~1` and `/` contain identical values. Incorrectly decoding `/~01` as `/` therefore passes both assertions. Use distinct values to distinguish the keys. |
| Pre-existing | `test_contract.py:270–271` — `test_mixed_numeric_rejections` | Both nested precision cases also contain a boolean-versus-number mismatch. That mismatch independently causes rejection, masking incorrect nested numeric comparisons. |
| Pre-existing and repeated in branch | `test_contract.py:220`, `test_named.py:40` | Python equality treats `1` and `1.0` as equal. These assertions cannot detect a successful `test` operation incorrectly replacing an integer with its floating-point comparison value. |
| Introduced by branch | `test_named.py:97–100` — `test_ordinary_input_subclasses` | The expected appended `True` is checked using ordinary equality, which also accepts integer `1`. This misses a scalar-kind regression in `add`. |

I confirmed all four coverage weaknesses by running deliberately incorrect implementations in memory. Each passed the complete 27-test suite.

## Verification

- `make test` passed all 27 collected tests.
- All seven new named-document tests failed against the base implementation.
- Existing implementation code, tests, Makefile and project checks remain intact.
- The working tree remains clean.

The coverage findings do not invalidate the new API’s functional compliance.