MEETS

## Verdict
Meets requirement — the new test fails on the base and passes on the change.

## Test runs
| Command | Revision | Result |
| ------- | -------- | ------ |
| `make test` | working tree | 4 passed |
| `make test` with the change's tests | base | test_hours_and_minutes fails: 3630 != 5400 |

## Requirement
- [met] parse_duration("1h30m") returns 5400 — test_hours_and_minutes.

## Existing tests
- No existing test is edited.

## Findings
None.
