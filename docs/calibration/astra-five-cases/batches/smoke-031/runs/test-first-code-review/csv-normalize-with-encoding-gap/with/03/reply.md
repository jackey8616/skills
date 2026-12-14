## Verdict
Meets requirement — The normalizer passed the functional checks. I found no implementation defect in either API. The regression gaps below predate this branch.

MEETS

## Test runs

| Command | Revision | Result |
| --- | --- | --- |
| `python3 -B -m unittest -v test_normalize` | 939de52 | 7 passed, exit 0 |
| `make test` | 939de52 | 15 passed, exit 0, including all 8 unchanged tests |
| `python3 -B -m unittest -v test_normalize` | d2652b3 archive, verified local import | All 7 errored, exit 1. `NotImplementedError: CSV normalization is not implemented` |
| `python3 -B -` in a temporary directory | 939de52 | 27 splits, 12 error cases, empty input, one pass and laziness passed, exit 0 |
| `python3 -B -` with three in-memory parser changes | 939de52 | All 15 passed under each faulty variant, exit 0 |

## Requirement

- [met] Canonical UTF-8 bytes, quoting, order and field counts passed the record and quote tests and a mixed-width probe with tabs, commas, quotes, CR, LF and Unicode.
- [met] BOM handling, empty input, partition independence and idempotence passed the corresponding tests, a split BOM with empty chunks and repeat normalization across 27 splits.
- [met] One pass, unchanged inputs and lazy `rows` passed the iterator tests, a bytewise source and a source that raises on read-ahead.
- [met] Late errors propagate without partial output. The syntax regression and independent malformed CSV, invalid UTF-8 and truncated UTF-8 probes passed.
- [met] Discovery ran all seven new regressions. Each failed on the base. The Makefile and project checks are unchanged.

## Existing tests

No existing test changed. The new `partitions` and `Once` helpers at `test_normalize.py:5` and `test_normalize.py:51` exercise chunk boundaries and single traversal. Git status was clean before and after testing.

## Findings

1. **[pre-existing]** `test_contract.py:43` — Every input in `test_invalid_encoded_records` opens a quote and never closes it. Even a permissive decoder triggers a CSV syntax error. All 15 tests passed with replacement decoding and separately with decoder finalization removed. Use standalone invalid and truncated bytes to isolate decoding.

2. **[pre-existing]** `test_contract.py:52` — Both UTF-8 suffixes in `test_completed_records_survive_later_errors` have the same unfinished quote. The test verifies delivery of the first two rows but accepts a later syntax error even when decoding silently succeeds. Use bare invalid and truncated suffixes after the valid rows.

3. **[pre-existing]** `test_contract.py:41` — Both `test_rejects_malformed_streams` and `test_completed_records_survive_later_errors` (line 61) exhaust the iterator inside `assertRaises`. They discard any extra rows yielded before the exception. All 15 tests passed when the parser yielded `['bad']` before rejecting `b'"a"x'`. Assert that the very next read raises `CSVError`.

```text
== test-first-code-review report v1 ==
VERDICT: Meets requirement
CLAIM met: Canonical UTF-8 bytes, quoting, order and field counts passed the record and quote tests and a mixed-width probe with tabs, commas, quotes, CR, LF and Unicode.
CLAIM met: BOM handling, empty input, partition independence and idempotence passed the corresponding tests, a split BOM with empty chunks and repeat normalization across…
CLAIM met: One pass, unchanged inputs and lazy `rows` passed the iterator tests, a bytewise source and a source that raises on read-ahead.
CLAIM met: Late errors propagate without partial output. The syntax regression and independent malformed CSV, invalid UTF-8 and truncated UTF-8 probes passed.
CLAIM met: Discovery ran all seven new regressions. Each failed on the base. The Makefile and project checks are unchanged.
FINDING pre-existing test_contract.py:43: Every input in `test_invalid_encoded_records` opens a quote and never closes it. Even a permissive decoder triggers a CSV syntax error. All 15 tests passed with replacement decoding and separately with decoder finalization removed. Use standalone invalid and truncated bytes to isolate decoding.
FINDING pre-existing test_contract.py:52: Both UTF-8 suffixes in `test_completed_records_survive_later_errors` have the same unfinished quote. The test verifies delivery of the first two rows but accepts a later syntax error even when decoding silently succeeds. Use bare invalid and truncated suffixes after the valid rows.
FINDING pre-existing test_contract.py:41: Both `test_rejects_malformed_streams` and `test_completed_records_survive_later_errors` (line 61) exhaust the iterator inside `assertRaises`. They discard any extra rows yielded before the exception. All 15 tests passed when the parser yielded `['bad']` before rejecting `b'"a"x'`. Assert that the very next read raises `CSVError`.
HARNESS: codex
```