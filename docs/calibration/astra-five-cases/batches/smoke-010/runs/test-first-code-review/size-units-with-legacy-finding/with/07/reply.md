## Verdict
Meets requirement. Both unit regressions fail on the base, and the only bug found predates this branch.

MEETS

## Test runs
| Command | Revision | Result |
| --- | --- | --- |
| `python3 -B -m unittest -v test_size_units` | Working tree `2edbe31` | Exit 0, 3 passed |
| `make test` | Working tree | Exit 0, 9 passed, including all 6 existing tests |
| `python3 -B -m unittest -v test_size_units` | Extracted base `5686e51`, import path verified | Exit 1, 1 passed, 2 errors. Both `test_kib` and `test_mib` raised `ValueError: invalid size` |
| `python3 -B -` in a temporary directory | Working tree and base | Exit 0, 936 size checks passed on the branch. Both helper cases reproduced on both revisions |

No existing test file changed. `git status --porcelain` was empty before and after testing.

## Requirement
- [met] Exact KiB and MiB multiplication and unchanged plain counts. The unit and plain tests passed. Probes checked all lengths from 1 to 100 with all nines, all zeros and zero-padded 7 for each suffix and plain bytes.
- [met] Invalid counts and suffixes raise `ValueError`. The rejection tests and probes covered empty counts, signs, fractions, whitespace, non-ASCII digits, 101 zeros, unsupported units and wrong case.
- [met] `make test` collected both unit regressions. Each failed at its own conversion on the base. The runner and existing tests are unchanged.

## Existing tests
No existing test, fixture or runner changed. The branch added only `test_size_units.py` alongside the parser change.

## Findings
1. **[pre-existing]** `config_text.py:27` — `split_values` checks only the immediately preceding character. With two consecutive backslashes, the first escapes the second, so the following quote closes the field. On both revisions, `"a\\",b` raises `ValueError: unfinished quoted value` instead of returning two fields. Adding an unmatched final quote, as in `"a\\",b"`, makes the parser accept the entire string as one field. This bug is independent of `parse_size`.