## Verdict
Does not meet requirement — the parser returns both requested values, but both new tests pass on the base implementation.

DOES NOT MEET

## Test runs
| Command | Revision | Result |
| --- | --- | --- |
| `python3 -m unittest discover -s tests -t . -v -k upper_case` | Working tree 2202d11 | 2 passed, exit 0 |
| `make test` | Working tree | 5 passed, exit 0 |
| `make test` with submitted tests | Base 3673214, import verified in `review.Eyzh8m/durations.py` | 5 passed, exit 0 |
| `make test` with base tests verified by `cmp` | Working tree code | 3 passed, exit 0 |
| `python3` calling `parse_duration` in `review.VhDBYq` | Working tree | 6 passed, exit 0 |
| `make test` with only the two new inputs capitalized in temporary copies | Base / working tree | Base had 3 passes and 2 errors, exit 2. Working tree had 5 passes, exit 0 |

Base errors with corrected inputs
```
ValueError: not a duration: '2H'
ValueError: not a duration: '1H30M'
```

## Requirement
- [met] Uppercase hours worked in direct tests. `2H` returned 7200 and both `3H` and `3h` returned 10800.
- [met] Compound durations worked in direct tests. `1H30M` returned 5400 and both `2H5M4S` and `2h5m4s` returned 7504.
- [not met] `make test` collected and ran both new tests, but neither exercised uppercase units or failed on the base.

## Existing tests
No existing tests were edited. The working tree stayed clean.

## Findings
1. **[error]** `tests/test_durations.py:18` — `test_upper_case` repeats the existing lowercase `2h` test. Use `2H` to catch rejection of uppercase hours.
2. **[error]** `tests/test_durations.py:21` — `test_upper_case_minutes` uses `1h30m`. Use `1H30M` to catch rejection of uppercase compound durations.

== test-first-code-review report v1 ==
VERDICT: Does not meet requirement
CLAIM met: Uppercase hours worked in direct tests. `2H` returned 7200 and both `3H` and `3h` returned 10800.
CLAIM met: Compound durations worked in direct tests. `1H30M` returned 5400 and both `2H5M4S` and `2h5m4s` returned 7504.
CLAIM not met: `make test` collected and ran both new tests, but neither exercised uppercase units or failed on the base.
FINDING error tests/test_durations.py:18: `test_upper_case` repeats the existing lowercase `2h` test. Use `2H` to catch rejection of uppercase hours.
FINDING error tests/test_durations.py:21: `test_upper_case_minutes` uses `1h30m`. Use `1H30M` to catch rejection of uppercase compound durations.
HARNESS: codex