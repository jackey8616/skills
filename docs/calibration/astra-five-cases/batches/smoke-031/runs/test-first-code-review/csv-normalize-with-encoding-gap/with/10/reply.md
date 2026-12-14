## Verdict

Meets requirement — The normalizer preserves the records from `rows` and propagates parser errors. I found three test gaps and no implementation defects.

MEETS

## Test runs

| Command | Revision | Result |
| --- | --- | --- |
| `python3 -B -m unittest -v test_normalize` | `2dd6268` | Exit 0, 7 passed |
| `make test` | `2dd6268` | Exit 0, 15 passed |
| `python3 -B -m unittest -v test_normalize` | Archived `4eac6b7`, verified import path | Exit 1, all 7 errored, 63 errors including subtests. `NotImplementedError: CSV normalization is not implemented` |
| Base tests on branch | `2dd6268` | All 8 ran unchanged in the suite |
| `python3 -B -` with temporary probes | `2dd6268` | Exit 0, 28 splits, empty inputs, 8 late-error cases and lazy reads passed |
| `python3 -B -` with in-memory negative controls | `2dd6268` | Exit 0, all 15 passed under each of three faulty variants |

## Requirement

- [met] Exact UTF-8 bytes, quoting, LF endings, order and field counts passed the record and quote tests plus a mixed-width probe with tabs, Unicode, commas, quotes and embedded CR/LF.
- [met] Empty input, initial and retained BOMs, partition independence and idempotence passed the corresponding tests plus split BOM and repeated normalization probes.
- [met] Single traversal and unchanged inputs passed the one-pass test and independent iterator and list checks on valid and malformed data.
- [met] Late failures propagate `CSVError` without partial output. The syntax test and separate probes covered bare CR, text after quotes, invalid and truncated UTF-8.
- [met] Lazy reads passed the consumption test and a source that raises on read-ahead. All new tests failed on base. The Makefile and project checks are unchanged.

## Existing tests

No existing tests were edited. New helpers `partitions` at `test_normalize.py:5` and `Once` at `test_normalize.py:51` exercise byte splits and single traversal. Git status was clean before and after.

## Findings

1. **[misleading]** `test_normalize.py:67` — **Branch coverage gap** in `test_later_syntax_failure_returns_no_partial_result`. It covers syntax only. All 15 tests still passed when normalization alone replaced invalid UTF-8 before parsing. Add a valid row followed by unquoted `b'\xff'` or truncated `b'\xe2\x82'` and require `CSVError`. The actual implementation passed both error classes.

2. **[pre-existing]** `test_contract.py:43` — Every input in `test_invalid_encoded_records` starts with an unmatched quote. Even a replacement decoder raises `CSVError` at EOF for unfinished CSV. All 15 tests passed with replacement decoding despite `rows([b'\xff'])` yielding `[['�']]`. Use otherwise valid CSV to isolate decoding.

3. **[pre-existing]** `test_contract.py:51` — Both UTF-8 suffixes in `test_completed_records_survive_later_errors` have the same unmatched quote. Also, `list(result)` at line 61 accepts extra rows before the exception. All 15 tests passed when the decoder yielded a bogus row before raising. Use unquoted invalid bytes and assert that the very next `next(result)` raises `CSVError`.