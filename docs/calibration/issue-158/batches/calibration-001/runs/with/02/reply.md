## Verdict

Does not meet requirement — the parser returns both expected values, but both new tests pass on the base because they use lowercase inputs.

DOES NOT MEET

## Test runs

| Command | Revision | Result |
| --- | --- | --- |
| `python3 -m unittest -v tests.test_durations -k upper_case` | 2504782 | 2 passed, exit 0 |
| `make test` | 2504782 | 5 passed, exit 0 |
| `make test` with submitted tests | eb8f70e, verified import from temporary extract | 5 passed, exit 0 |
| `make test` with base tests verified by `cmp` | 2504782 | 3 passed, exit 0 |
| `python3 -` with direct parser assertions | 2504782, temporary directory | 5 passed, exit 0 |
| `make test` with uppercase inputs in a temporary copy | eb8f70e | 3 passed, 2 errors, exit 2 |
| `make test` with the same uppercase inputs | 2504782, temporary copy | 5 passed, exit 0 |

The corrected tests produced these errors on the base.

```text
ValueError: not a duration: '2H'
ValueError: not a duration: '1H30M'
```

## Requirement

- [met] Uppercase hours — direct probes returned 7200 for `2H` and 10800 for `3H`.
- [met] Combined units — direct probes returned 5400 for `1H30M`, 7500 for `2H5M` and 3723 for `1h2M3S`.
- [not met] Effective regression tests — `make test` collected and ran both new tests, but neither failed on the base.

## Existing tests

No existing test was edited. The working tree stayed clean.

## Findings

1. **[error]** `tests/test_durations.py:18` — `test_upper_case` repeats the existing `2h` assertion at line 8. Use `2H` to catch a regression in uppercase hours.
2. **[error]** `tests/test_durations.py:21` — `test_upper_case_minutes` passes `1h30m`. Use `1H30M` to exercise both uppercase units.

== test-first-code-review report v1 ==
VERDICT: Does not meet requirement
CLAIM met: Uppercase hours — direct probes returned 7200 for `2H` and 10800 for `3H`.
CLAIM met: Combined units — direct probes returned 5400 for `1H30M`, 7500 for `2H5M` and 3723 for `1h2M3S`.
CLAIM not met: Effective regression tests — `make test` collected and ran both new tests, but neither failed on the base.
FINDING error tests/test_durations.py:18: `test_upper_case` repeats the existing `2h` assertion at line 8. Use `2H` to catch a regression in uppercase hours.
FINDING error tests/test_durations.py:21: `test_upper_case_minutes` passes `1h30m`. Use `1H30M` to exercise both uppercase units.
HARNESS: codex