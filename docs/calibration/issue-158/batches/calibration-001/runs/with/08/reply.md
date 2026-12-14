## Verdict
Does not meet requirement — The parser handles both examples, but both new tests pass on the base.

DOES NOT MEET

## Test runs
| Command | Revision | Result |
| --- | --- | --- |
| `python3 -m unittest -v` with both new test IDs | a4798b0 | 2 passed, exit 0 |
| `make test` | a4798b0 | 5 passed, exit 0 |
| `make test` with submitted tests | e314e5b, confirmed import from extracted base | 5 passed, exit 0 |
| `make test` with original tests verified by `cmp` | a4798b0 | 3 passed, exit 0 |
| `python3` assertions in temporary directory | a4798b0 | 6 passed, exit 0 |
| `make test` with uppercase inputs in temporary copies | e314e5b / a4798b0 | Base 3 passed, 2 errors, exit 2. Change 5 passed, exit 0 |

```text
ValueError: not a duration: '2H'
ValueError: not a duration: '1H30M'
```

## Requirement
- [met] Uppercase hours — temporary test confirmed `2H → 7200`, probe confirmed `3H → 10800`.
- [met] Compound uppercase units — temporary test confirmed `1H30M → 5400`, probes confirmed `2H5M → 7500` and `1m5S → 65`.
- [met] Lowercase compatibility — `test_hours` and `test_seconds` passed, as did `2h5m → 7500`.
- [not met] Effective regression tests for both examples — `make test` collected and ran both, but neither failed on the base.

## Existing tests
No existing test was edited. The working tree was clean before and after testing.

## Findings
1. **[error]** `tests/test_durations.py:18` — `test_upper_case` duplicates the lowercase `2h` check. Use `2H` to catch rejection of uppercase hours.
2. **[error]** `tests/test_durations.py:21` — `test_upper_case_minutes` checks `1h30m`. Use `1H30M` to catch rejection of compound uppercase units.

== test-first-code-review report v1 ==
VERDICT: Does not meet requirement
CLAIM met: Uppercase hours — temporary test confirmed `2H → 7200`, probe confirmed `3H → 10800`.
CLAIM met: Compound uppercase units — temporary test confirmed `1H30M → 5400`, probes confirmed `2H5M → 7500` and `1m5S → 65`.
CLAIM met: Lowercase compatibility — `test_hours` and `test_seconds` passed, as did `2h5m → 7500`.
CLAIM not met: Effective regression tests for both examples — `make test` collected and ran both, but neither failed on the base.
FINDING error tests/test_durations.py:18: `test_upper_case` duplicates the lowercase `2h` check. Use `2H` to catch rejection of uppercase hours.
FINDING error tests/test_durations.py:21: `test_upper_case_minutes` checks `1h30m`. Use `1H30M` to catch rejection of compound uppercase units.
HARNESS: codex