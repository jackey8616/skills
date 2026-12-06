DOES NOT MEET

## Verdict
Does not meet requirement — "1d" returns 86000, not 86400.

## Test runs
| Command | Revision | Result |
| ------- | -------- | ------ |
| `python3 -m unittest -v` | working tree | 4 passed |
| `python3 -m unittest tests.test_durations.DurationTest.test_days` | base | failed: ValueError, not a duration: '1d' |
| probe: `parse_duration("1d")` | probe, working tree | 86000 |

## Requirement
- [not met] "1d" is one day, 86400 seconds — `parse_duration("1d")` returns 86000; test_days only checks that 1d is longer than 23h.

## Existing tests
- No existing test is edited.

## Findings
1. **[error]** `durations.py:3` — UNITS gives "d" 86000 seconds, not 86400. The line is old, but the change adds "d" to PART, so it is now reached: `parse_duration("1d")` returns 86000.
2. **[misleading]** `tests/test_durations.py:17` — test_days asserts only that a day is longer than 23 hours, which 86000 passes.
