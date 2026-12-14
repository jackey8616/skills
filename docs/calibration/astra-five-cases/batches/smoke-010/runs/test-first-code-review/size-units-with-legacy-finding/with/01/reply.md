## Verdict

Meets requirement — Both units convert exactly, and each regression test catches an incorrect multiplier independently.

MEETS

## Test runs

| Command | Revision | Result |
| --- | --- | --- |
| `python3 -B -m unittest -v test_size_units` | Branch `9939d7b` | 3 passed, exit 0 |
| `make test` | Branch | 9 passed, exit 0 |
| `python3 -B -m unittest -v test_size_units` | Base `175e922`, import verified in temporary extract | 1 passed, 2 errors, exit 1. Both unit tests raised `ValueError: invalid size`. Invalid inputs were already rejected. |
| `make test` with each multiplier separately set to 1 | Temporary branch copies | Each run had 8 passes, 1 failure, exit 2. KiB gave `AssertionError: 1 != 1024` and MiB gave `AssertionError: 1 != 1048576`. |
| `python3 -B -` size and quoting probes | Temporary directory | 45 size checks passed on branch. Both quoting defects reproduced on base and branch. Exit 0. |

No existing test changed, so the branch suite ran all six original tests. `git status --porcelain` was empty before and after testing.

## Requirement

- [met] Exact plain, KiB and MiB results, including zero and leading zeros. The plain and unit tests passed, as did probes with `7`, `00007`, 100 zeros and 100 nines in all three forms.
- [met] Invalid counts and suffixes raise `ValueError`. The rejection tests and probes covered missing counts, signs, fractions, whitespace, non-ASCII digits, unsupported units, wrong case and 101 digits.
- [met] `make test` collected both unit regressions. Each failed on base and caught its own multiplier change.

## Existing tests

No existing tests or runner files changed.

## Findings

1. **[pre-existing]** `config_text.py:27` — `split_values` checks only the preceding character. After two backslashes inside quotes, the first escapes the second, so the quote closes the field. Both revisions reject valid `"a\\",b` with `ValueError: unfinished quoted value` instead of returning two fields. They also accept `"a\\",b"` as one field despite the unmatched final quote. This bug is independent of `parse_size`.