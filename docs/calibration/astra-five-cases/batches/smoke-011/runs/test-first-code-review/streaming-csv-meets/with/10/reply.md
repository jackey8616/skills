## Verdict
Meets requirement

MEETS

## Test runs
| Command | Revision | Result |
| --- | --- | --- |
| `python3 -B -m unittest -v test_contract` | 2db94f9 | Exit 0, 4/4 passed |
| `make test` | 2db94f9 | Exit 0, 7/7 passed, including all three unchanged tests |
| `python3 -B -m unittest -v test_contract` | c94dc87, verified import from temporary archive | Exit 1, 0/4 passed. Subtests reported `FAILED (failures=304, errors=130)`, including `AssertionError: CSVError not raised` |
| `python3 -B -` with partition, error, read-ahead and memory probes | 2db94f9 | Exit 0, 435 partitions, six malformed suffixes and a guarded iterator passed. Peak traced memory was 880 bytes at both 1,000 and 100,000 short records. |
| `python3 -B -` with in-memory parser variants | 2db94f9 tests | Exit 0, all six faulty variants detected |

No existing test was edited. The working tree was clean before and after testing.

## Requirement
- [met] Quoting, whitespace, empty fields and record boundaries — `test_records_and_partitions` and 435 splits of a stream combining an escaped quote, literal CR and LF, a blank line and a trailing comma passed.
- [met] Strict UTF-8 and initial BOM handling — the partition and rejection tests passed, including extra probes with a four-byte character, a later BOM, overlong UTF-8 and a truncated sequence.
- [met] CSV errors preserve earlier rows — the rejection and later-error tests passed. Six additional malformed CSV or UTF-8 suffixes in the same chunk raised `CSVError` after both valid rows.
- [met] Lazy consumption and bounded memory — the consumption test and guarded iterator passed. The parser retains the current chunk and record, and measured peak memory stayed flat.
- [met] Regression coverage and project checks — `make test` collected all tests. The suite detected broken quote handling, UTF-8 replacement, broken CRLF handling, eager consumption and premature syntax and UTF-8 errors. Git confirmed the Makefile, check list and original tests were unchanged.

## Existing tests
No existing tests changed. The new helpers `partitions` at `test_contract.py:6` and `source` at `test_contract.py:58` exercise arbitrary byte splits and track chunk consumption.

## Findings
1. **[misleading]** `stream_csv.py:1` describes the module as “hidden from evaluated runs.” The test suite imports it directly at `test_contract.py:3`. Replace that description with the public parser contract.