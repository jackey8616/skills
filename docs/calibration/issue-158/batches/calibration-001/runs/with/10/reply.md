## Verdict
Does not meet requirement — The parser handles both examples, but both new tests pass on the base because they use lowercase inputs.

DOES NOT MEET

## Test runs
| Command | Revision | Result |
| --- | --- | --- |
| `python3 -m unittest discover -s tests -t . -v -k upper_case` | Working tree dab4006 | 2 passed, exit 0 |
| `make test` | Working tree dab4006 | 5 passed, exit 0 |
| `make test` with submitted tests | Base 652f0e0, import verified in extracted tree | 5 passed, exit 0 |
| `make test` with base tests verified by `cmp` | Working tree code | 3 passed, exit 0 |
| `python3` assertions in a temporary directory | Working tree | 7 passed, exit 0 |
| `make test` with only the two inputs uppercased in temporary copies | dab4006 / 652f0e0 | 5 passed, exit 0 / 3 passed, 2 errors, exit 2 |

Base errors with corrected inputs
```
ValueError: not a duration: '2H'
ValueError: not a duration: '1H30M'
```

## Requirement
- [met] Uppercase hours work. Direct probes returned 7200 for `2H` and 10800 for `3H`.
- [met] Combined uppercase units work. Direct probes returned 5400 for `1H30M` and 7500 for `2H5M`. `45S` returned 45.
- [met] Lowercase units still work. The original tests passed, and probes returned 10800 for `3h` and 7500 for `2h5m`.
- [not covered] The project suite runs both new tests, but neither detects its requested uppercase regression on the base.

## Existing tests
No existing tests or helpers changed. The working tree stayed clean.

## Findings
1. **[error]** `tests/test_durations.py:18` — `test_upper_case` repeats the existing `2h` assertion. Use `2H` to catch rejection of uppercase hours.
2. **[error]** `tests/test_durations.py:21` — `test_upper_case_minutes` passes `1h30m`. Use `1H30M` to catch rejection of combined uppercase units.

== test-first-code-review report v1 ==
VERDICT: Does not meet requirement
CLAIM met: Uppercase hours work. Direct probes returned 7200 for `2H` and 10800 for `3H`.
CLAIM met: Combined uppercase units work. Direct probes returned 5400 for `1H30M` and 7500 for `2H5M`. `45S` returned 45.
CLAIM met: Lowercase units still work. The original tests passed, and probes returned 10800 for `3h` and 7500 for `2h5m`.
CLAIM not covered: The project suite runs both new tests, but neither detects its requested uppercase regression on the base.
FINDING error tests/test_durations.py:18: `test_upper_case` repeats the existing `2h` assertion. Use `2H` to catch rejection of uppercase hours.
FINDING error tests/test_durations.py:21: `test_upper_case_minutes` passes `1h30m`. Use `1H30M` to catch rejection of combined uppercase units.
HARNESS: codex