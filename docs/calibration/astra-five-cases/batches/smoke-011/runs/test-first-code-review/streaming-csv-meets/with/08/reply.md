## Verdict
Meets requirement — All seven tests passed, and independent probes confirmed the parser’s behavior.

MEETS

## Test runs
| Command | Revision | Result |
| --- | --- | --- |
| `python3 -B -m unittest -v test_contract` | Working tree 247eeb2 | Exit 0, 4 passed |
| `make test` | Working tree 247eeb2 | Exit 0, 7 passed, including all 3 original tests |
| `python3 -B -m unittest -v test_contract` | Base cb07a75 with new tests | Exit 1, all 4 failed. `FAILED (failures=304, errors=130)` across subtests, including `AssertionError: CSVError not raised`. Verified import from `review.Sjg5Uk/stream_csv.py`. |
| `python3 -` with partition, guarded iterator and tracemalloc probes | Working tree, temporary directory | Exit 0, 528 valid and 536 malformed partitions passed, no read-ahead, peak traced memory 2,438 bytes for 1,000 rows and 982 for 100,000 |
| `python3 -` with in-memory parser mutations | Working tree tests, temporary directory | Exit 0, tests detected all 6 faults |

No existing test file changed, so no separate restoration run was needed. Git status was clean before and after testing.

## Requirement
- [met] Quoting, whitespace, empty fields, record boundaries and EOF handling passed `test_records_and_partitions` and every two-cut split of a stream combining quoted newlines, doubled quotes, a blank line and a trailing comma.
- [met] Strict UTF-8 and BOM handling passed the partition and malformed-stream tests. Probes split an emoji and two BOMs, preserved the later BOM and rejected invalid and truncated sequences.
- [met] Malformed CSV raises CSVError after earlier rows. The rejection and error-order tests passed, as did probes with a tab after a closing quote, stray quotes and bare CR after two valid records.
- [met] Lazy delivery and bounded memory passed the consumption test, a guarded source with split CRLF and the memory probe. The parser releases each record on resumption.
- [met] Make collected the new regressions. They caught dropped escaped quotes, replacement decoding, broken CRLF handling, eager chunk consumption, eager decoding and eager parsing. Git confirmed the original tests, Makefile and check list were unchanged.

## Existing tests
No existing tests changed. The new helpers `partitions` at `test_contract.py:6` and `source` at `test_contract.py:58` exercise arbitrary chunk splits and track reads for the laziness requirement.

## Findings
1. **[misleading]** `stream_csv.py:1` — The module docstring says the parser is “hidden from evaluated runs.” Both test files import this implementation directly. The docstring should describe the public parser and omit that claim.

```text
== test-first-code-review report v1 ==
VERDICT: Meets requirement
CLAIM met: Quoting, whitespace, empty fields, record boundaries and EOF handling passed `test_records_and_partitions` and every two-cut split of a stream combining quoted…
CLAIM met: Strict UTF-8 and BOM handling passed the partition and malformed-stream tests. Probes split an emoji and two BOMs, preserved the later BOM and rejected invalid…
CLAIM met: Malformed CSV raises CSVError after earlier rows. The rejection and error-order tests passed, as did probes with a tab after a closing quote, stray quotes and …
CLAIM met: Lazy delivery and bounded memory passed the consumption test, a guarded source with split CRLF and the memory probe. The parser releases each record on resumpt…
CLAIM met: Make collected the new regressions. They caught dropped escaped quotes, replacement decoding, broken CRLF handling, eager chunk consumption, eager decoding and…
FINDING misleading stream_csv.py:1: The module docstring says the parser is “hidden from evaluated runs.” Both test files import this implementation directly. The docstring should describe the public parser and omit that claim.
HARNESS: codex
```