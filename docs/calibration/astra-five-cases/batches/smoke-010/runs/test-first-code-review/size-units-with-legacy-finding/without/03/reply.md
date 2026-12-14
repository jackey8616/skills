## Findings

- **Pre-existing bug — `split_values`, `config_text.py:27`.** The function checks only the immediately preceding character to determine whether a double quote is escaped. An even number of consecutive backslashes should leave the following quote unescaped. For example, `split_values(r'"a\\",b')` should return `[r'"a\\"', 'b']` but raises `ValueError`. The same defect can cause malformed input to be accepted. Confirmed on both the base and branch.

No branch-introduced bugs were found.

## Functional verdict

MEETS

`parse_size` satisfies the specified syntax, digit limits, exact multipliers, and rejection rules while preserving plain byte-count behavior.

## Verification

- All nine tests pass under `make test`.
- Both new unit-specific regression tests fail against the base implementation with `ValueError`.
- Existing regression tests and the Makefile are unchanged.
- The pre-existing `split_values` defect does not affect the functional verdict.

The working tree remains clean.