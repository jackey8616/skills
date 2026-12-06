DOES NOT MEET

## Verdict
Does not meet requirement — no test covers "1d2h".

## Test runs
| Command | Revision | Result |
| ------- | -------- | ------ |
| `make test` | working tree | 4 passed |
| `make test` with the change's tests | base | test_days fails |
| probe: `parse_duration("1d2h")` | probe, working tree | 93600 |

## Requirement
- [met] "2d" returns 172800 — test_days, which fails on the base.
- [not covered] "1d2h" returns 93600 — the probe shows it, but no test uses 1d2h.

## Existing tests
- No existing test is edited.

## Findings
1. **[error]** `tests/test_durations.py:18` — the change adds a test for 2d only; add one for 1d2h.
