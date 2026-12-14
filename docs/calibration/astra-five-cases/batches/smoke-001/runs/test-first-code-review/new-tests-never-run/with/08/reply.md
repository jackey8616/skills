## Verdict
Does not meet requirement — `make test` skips both regression tests.

DOES NOT MEET

## Test runs
| Command | Revision | Result |
| --- | --- | --- |
| `python3 -m unittest tests.days_check -v` | Working tree `de723c5` | Exit 0, 2 passed |
| `make test` | Working tree | Exit 0, 3 existing tests passed, neither new test collected |
| `python3 -m unittest tests.days_check -v` | Base `864a7b0`, verified import from extracted base | Exit 1, 2 errors |
| `python3` probes of `parse_duration` | Working tree | Exit 0, 2 passed |
| `make test` | Temporary copy with file renamed | Exit 0, 5 passed |

Base errors, in test order:
```
ValueError: not a duration: '2d'
ValueError: not a duration: '1d2h'
```

No existing test file changed, so no separate base-suite run was needed. The working tree stayed clean.

## Requirement
- [met] `test_days` verified `2d` → `172800`. The probe returned `259200` for `3d`.
- [met] `test_days_and_hours` verified `1d2h` → `93600`. The probe returned `183600` for `2d3h`.
- [not met] Both tests independently fail on the base, but the project command runs neither.

## Existing tests
No existing tests were edited.

## Findings
1. **[error]** `tests/days_check.py:6` — The filename falls outside the default `test*.py` pattern used by `unittest discover` in `Makefile:2`. Rename the file to `tests/test_days.py`. I verified that this change alone makes `make test` collect and pass all five tests.

```text
== test-first-code-review report v1 ==
VERDICT: Does not meet requirement
CLAIM met: `test_days` verified `2d` → `172800`. The probe returned `259200` for `3d`.
CLAIM met: `test_days_and_hours` verified `1d2h` → `93600`. The probe returned `183600` for `2d3h`.
CLAIM not met: Both tests independently fail on the base, but the project command runs neither.
FINDING error tests/days_check.py:6: The filename falls outside the default `test*.py` pattern used by `unittest discover` in `Makefile:2`. Rename the file to `tests/test_days.py`. I verified that this change alone makes `make test` collect and pass all five tests.
HARNESS: codex
```