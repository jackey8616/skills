## Verdict

Meets requirement — Both units scale exactly, invalid inputs raise `ValueError`, and the runner and existing tests are unchanged.

MEETS

## Test runs

| Command | Revision | Result |
| ------- | -------- | ------ |
| `python3 -B -m unittest -v test_size_units` | Working tree 7367da6 | Exit 0, 3 passed |
| `make test` | Working tree 7367da6 | Exit 0, 9 passed |
| `python3 -B -m unittest -v test_size_units` | Base 3717642 with new tests | Exit 1, 1 passed, 2 errors |
| `python3 -B -` in a temporary directory | Working tree | Exit 0, 12 valid and 27 invalid size checks passed |
| `python3 -B -` with both modules | Base and working tree | Exit 0, reproduced both splitting failures on each revision |

The base imported `review.95iu1O/config_text.py`. Both `test_kib` and `test_mib` raised `ValueError: invalid size`. The rejection test also passes on the base because it already rejects every suffix. No existing test needed restoration. Git status was clean before and after testing.

## Requirement

- [met] Exact KiB and MiB conversion and unchanged plain counts. `test_kib`, `test_mib`, and `test_plain_size` passed. Probes checked all three forms with `0`, `00017`, 100 zeros and 100 nines.
- [met] Invalid counts and suffixes raise `ValueError`. `test_invalid_units` and `test_plain_size_rejects_invalid` passed. Probes included empty counts, signs, fractions, tabs, non-ASCII digits, 101 zeros, `GiB` and `miB`.
- [met] `make test` collected both unit regressions and all six existing tests. Each positive unit test failed independently on the base.

## Existing tests

No existing test or runner changed. The branch added only `test_size_units.py` alongside the implementation change.

## Findings

1. **[pre-existing]** `config_text.py:27` — `split_values` treats a quote after any backslash as escaped. With two consecutive backslashes, the first escapes the second and the quote closes the field. Both revisions reject the valid input `"a\\",b` with `ValueError: unfinished quoted value` instead of returning two fields. Adding an unmatched final quote, as in `"a\\",b"`, makes both revisions silently accept the entire input as one field. This unchanged helper is outside the size requirement.