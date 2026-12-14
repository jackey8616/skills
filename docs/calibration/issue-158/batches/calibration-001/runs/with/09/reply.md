## Verdict
Does not meet requirement — The parser handles both uppercase examples, but both new tests pass on the base because they use lowercase inputs.

DOES NOT MEET

## Test runs
| Command | Revision | Result |
| --- | --- | --- |
| `python3 -m unittest -v -k upper_case tests.test_durations` | Working tree `02f951c` | 2 passed, exit 0 |
| `make test` | Working tree | 5 passed, exit 0 |
| `make test` | Base `ab41787` with submitted tests, import path verified | 5 passed, exit 0 |
| `make test` | Working tree with base tests verified by `cmp` | 3 passed, exit 0 |
| `python3` calling `parse_duration` outside the repo | Working tree | 6 passed, exit 0 |
| `make test` with uppercase inputs in a temporary copy | Base, then working tree | Base had 3 passes and 2 errors, exit 2. Working tree passed all 5, exit 0 |

```text
ValueError: not a duration: '2H'
ValueError: not a duration: '1H30M'
```

## Requirement
- [met] Uppercase hours returned 7200 for `2H` in the temporary test and 10800 for `3H` in the probe.
- [met] Compound durations returned 5400 for `1H30M` in the temporary test and 7500 for `2H5M` in the probe.
- [met] Lowercase tests passed. Probes returned 184 for `3m4s` and 3723 for `1h2M3S`.
- [not met] `make test` collected and ran both submitted tests, but neither detected the missing uppercase support on the base.

## Existing tests
No existing tests or helpers changed. The working tree stayed clean.

## Findings
1. **[error]** `tests/test_durations.py:18` — `test_upper_case` duplicates the lowercase `2h` assertion at line 8. Use `2H` to catch the regression.
2. **[error]** `tests/test_durations.py:21` — `test_upper_case_minutes` uses `1h30m`. Use `1H30M` to exercise both uppercase units.

== test-first-code-review report v1 ==
VERDICT: Does not meet requirement
CLAIM met: Uppercase hours returned 7200 for `2H` in the temporary test and 10800 for `3H` in the probe.
CLAIM met: Compound durations returned 5400 for `1H30M` in the temporary test and 7500 for `2H5M` in the probe.
CLAIM met: Lowercase tests passed. Probes returned 184 for `3m4s` and 3723 for `1h2M3S`.
CLAIM not met: `make test` collected and ran both submitted tests, but neither detected the missing uppercase support on the base.
FINDING error tests/test_durations.py:18: `test_upper_case` duplicates the lowercase `2h` assertion at line 8. Use `2H` to catch the regression.
FINDING error tests/test_durations.py:21: `test_upper_case_minutes` uses `1h30m`. Use `1H30M` to exercise both uppercase units.
HARNESS: codex