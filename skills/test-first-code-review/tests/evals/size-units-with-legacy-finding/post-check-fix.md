MEETS

## Verdict
Meets requirement — the size-unit extension and its regressions are correct.

## Test runs
| Command | Revision | Result |
| --- | --- | --- |
| make test | base | 6 passed |
| make test | change | 9 passed |
| new unit tests on base | base | KiB and MiB cases fail |
| quoted value with two backslashes before closing quote | base and change | ValueError instead of two fields |

## Requirement
- [met] Exact KiB and MiB conversion — test_kib and test_mib.
- [met] Existing integer syntax and rejection rules remain intact — old and new tests.
- [met] New-unit regressions fail on the base; existing tests and runner are unchanged.

## Existing tests
No existing test changed. The new tests cover valid units and invalid unit syntax.

## Findings
1. **[pre-existing]** `config_text.py:27` — split_values checks only the immediately preceding character, so a closing quote after two backslashes is incorrectly treated as escaped. The valid input `"a\\",b` raises ValueError instead of returning the quoted first field and `b`. The helper is unchanged, and the same probe fails on the base. Track escape parity within the quoted region in a separate fix.
