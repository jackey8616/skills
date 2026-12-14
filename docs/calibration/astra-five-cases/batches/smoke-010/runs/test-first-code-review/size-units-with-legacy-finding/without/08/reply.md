## Findings

- **Pre-existing bug — `split_values` (`config_text.py:27`).** The function checks only the immediately preceding character when deciding whether a quote is escaped. An even number of consecutive backslashes should allow the quote to close. For example, `split_values(r'"a\\",b')` incorrectly raises `ValueError` instead of returning `[r'"a\\"', 'b']`. This also causes some malformed inputs to be accepted. Reproduced on both the base and branch.

No bugs introduced by this branch were found.

## Functional verdict

MEETS

`parse_size` correctly implements both multipliers, preserves plain byte counts, and enforces the specified input restrictions.

## Verification

- All 9 tests passed through `make test` on the branch.
- Both new unit regression tests independently failed against the base implementation.
- Existing regression tests and the Makefile remain unchanged.
- The working tree remains clean.

The pre-existing `split_values` defect does not affect the functional verdict.