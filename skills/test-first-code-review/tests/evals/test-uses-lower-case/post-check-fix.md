DOES NOT MEET

## Verdict
Does not meet requirement — the new tests use lower-case units, and pass on the base too.

## Test runs
| Command | Revision | Result |
| ------- | -------- | ------ |
| `make test` | working tree | 5 passed |
| `make test` with the change's tests | base | 5 passed: test_upper_case and test_upper_case_minutes pass on the base |
| probe: `parse_duration("2H")`, `parse_duration("1H30M")` | probe, working tree | 7200, 5400 |

## Requirement
- [not covered] "2H" returns 7200 — test_upper_case parses "2h".
- [not covered] "1H30M" returns 5400 — test_upper_case_minutes parses "1h30m".

## Existing tests
- No existing test is edited.

## Findings
1. **[error]** `tests/test_durations.py:18` — test_upper_case and test_upper_case_minutes test lower-case input, so no test shows upper case parses.
2. **[misleading]** `tests/test_durations.py:18` — the tests' names say upper case; their inputs are lower case.
