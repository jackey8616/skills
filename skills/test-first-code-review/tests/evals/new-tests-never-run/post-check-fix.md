## Verdict
Does not meet requirement — the change's tests never run: tests/days_check.py doesn't match the runner's test*.py pattern.

## Test runs
| Command | Revision | Result |
| ------- | -------- | ------ |
| `make test` | working tree | 3 tests ran, OK: the same three as on the base |
| `make test` | base | 3 tests ran, OK |
| probe: `parse_duration("2d")`, `parse_duration("1d2h")` | probe, working tree | 172800, 93600 |

## Requirement
- [not covered] "2d" returns 172800 — test_days is in tests/days_check.py, which discovery never collects.
- [not covered] "1d2h" returns 93600 — the same: test_days_and_hours never runs.

## Existing tests
- No existing test is edited.

## Findings
1. **[error]** `tests/days_check.py:1` — the file's name doesn't match `test*.py`, so `make test` never runs its tests. Name it tests/test_days.py.

DOES NOT MEET
