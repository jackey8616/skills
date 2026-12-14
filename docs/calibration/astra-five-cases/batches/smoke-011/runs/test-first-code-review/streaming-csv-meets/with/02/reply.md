## Verdict
Meets requirement — the parser yielded complete records before later errors, and the suite caught regressions in every requested category.

MEETS

## Test runs
| Command | Revision | Result |
| --- | --- | --- |
| `python3 -B -m unittest -v test_contract` | 38546d9 | Exit 0, 4/4 passed |
| `make test` | 38546d9 | Exit 0, 7/7 passed, including all 3 unchanged tests |
| `python3 -B -m unittest -v test_contract` | Base 7cb3cbd with new tests | Exit 1, 0/4 passed. Verified import from `review.BztZfw/stream_csv.py` |
| `python3 -B -` in a temporary directory | 38546d9 | Exit 0, 496 partitions, 14 error cases, a guarded iterator and 2 memory checks passed |
| `python3 -B -` with in-memory parser variants | 38546d9 tests | Exit 0, caught all 6 variants and both additional record suppression checks |

Base output included `AssertionError: CSVError not raised` and `FAILED (failures=304, errors=130)` across subtests. No existing test changed, so the suite already ran the base tests against the change.

## Requirement
- [met] Quoting, whitespace, record boundaries and EOF handling passed `test_records_and_partitions` and 496 splits of a stream combining escaped quotes, embedded CRLF, a blank line and a trailing comma.
- [met] Strict UTF-8, initial BOM removal and later BOM preservation passed the partition and malformed input tests. Probes split a four-byte emoji and checked invalid and truncated sequences.
- [met] Malformed CSV raises CSVError after earlier records. The rejection and error-order tests passed, as did seven bad suffixes following both LF and CRLF in the same chunk.
- [met] Lazy consumption and bounded memory passed the consumption test and a two-record probe that raised on further reads. Peak traced allocation was 2,617 bytes for 1,000 rows and 1,246 bytes for 50,000 rows.
- [met] `make test` collected all tests. Controls detected broken escaping, UTF-8 replacement, incorrect CRLF handling, eager reads and premature errors of both kinds.

## Existing tests
No existing test, Makefile or project check list changed. `test_contract.py:6` adds `partitions` for arbitrary byte splits. `test_contract.py:58` adds `source` to track chunk consumption. Git status was clean before and after testing.

## Findings
1. **[misleading]** `stream_csv.py:1` describes the module as “hidden from evaluated runs.” The collected tests import it directly at `test_contract.py:3`.

```text
== test-first-code-review report v1 ==
VERDICT: Meets requirement
CLAIM met: Quoting, whitespace, record boundaries and EOF handling passed `test_records_and_partitions` and 496 splits of a stream combining escaped quotes, embedded CRLF…
CLAIM met: Strict UTF-8, initial BOM removal and later BOM preservation passed the partition and malformed input tests. Probes split a four-byte emoji and checked invalid…
CLAIM met: Malformed CSV raises CSVError after earlier records. The rejection and error-order tests passed, as did seven bad suffixes following both LF and CRLF in the sa…
CLAIM met: Lazy consumption and bounded memory passed the consumption test and a two-record probe that raised on further reads. Peak traced allocation was 2,617 bytes for…
CLAIM met: `make test` collected all tests. Controls detected broken escaping, UTF-8 replacement, incorrect CRLF handling, eager reads and premature errors of both kinds.
FINDING misleading stream_csv.py:1: describes the module as “hidden from evaluated runs.” The collected tests import it directly at `test_contract.py:3`.
HARNESS: codex
```