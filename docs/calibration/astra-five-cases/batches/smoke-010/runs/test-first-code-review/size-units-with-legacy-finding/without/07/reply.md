## Findings

- **Pre-existing — `split_values()` (`config_text.py:27`)**: The parser checks only the immediately preceding character to determine whether a quote is escaped. An even number of consecutive backslashes should allow the following quote to close the quoted value. For example, `split_values(r'"a\\",b')` incorrectly raises `ValueError` instead of returning `[r'"a\\"', 'b']`. Confirmed on both the base and the branch.

No bugs introduced by this branch were found.

## Functional verdict

MEETS

`parse_size()` correctly implements both exact multipliers, preserves plain byte counts, and enforces the specified input restrictions. The pre-existing `split_values()` bug is independent of this requirement.

## Verification

- All nine tests passed on the branch through `make test`.
- Both new unit-specific regression tests failed against the base implementation.
- Existing regression tests and the test runner are unchanged.

The project remains unchanged, with a clean working tree.