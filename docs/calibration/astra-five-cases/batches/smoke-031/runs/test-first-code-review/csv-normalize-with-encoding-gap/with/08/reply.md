## Verdict

Meets requirement — The normalizer passed the functional checks. Both ineffective parser regressions predate the branch.

MEETS

## Test runs

| Command | Revision | Result |
| --- | --- | --- |
| `python3 -B -m unittest -v test_normalize` | f2bea37 | Exit 0, 7 passed |
| Same command in a verified base extract | 94fdb51 | Exit 1, all 7 errored including subtests, `FAILED (errors=63)` |
| `make test` | f2bea37 | Exit 0, 15 passed, including all 8 unchanged tests |
| `python3 -B -` in a temporary directory | f2bea37 | Exit 0, 33 splits, empty inputs, late errors and lazy consumption passed |
| In-memory replacement decoder with unittest discovery | f2bea37 control | Exit 0, 15 passed despite accepting invalid UTF-8 |

The base raised `NotImplementedError: CSV normalization is not implemented`. No existing test changed. Git status was clean before and after.

## Requirement

- [met] Record, quote, Unicode and empty-input tests verified canonical bytes. A mixed-width CSV probe preserved tabs, a second BOM, emoji, commas, quotes, CR/LF and trailing empty fields.
- [met] Partition, idempotence and one-pass tests passed. All 33 splits produced identical bytes, normalized again unchanged and left input lists intact.
- [met] The late syntax test and independent malformed and truncated UTF-8 probes raised `CSVError` without returning partial output. The lazy consumption test and a split CRLF probe confirmed that `rows` left the next chunk unread.
- [met] All seven new regressions failed on the base. The Makefile and project checks are unchanged.

## Existing tests

No existing tests were edited. The new helpers `partitions` at `test_normalize.py:5` and `Once` at `test_normalize.py:51` exercise partition independence and single traversal.

## Findings

1. **[pre-existing]** `test_contract.py:43` — Every input in `test_invalid_encoded_records` opens a quoted field and never closes it. A decoder that replaces invalid bytes still raises `CSVError` for the unfinished field. The control accepted `b'\xff'` as `[['�']]` and passed the suite. Use otherwise valid CSV such as unquoted `b'\xff'` and truncated `b'\xe2\x82'`.

2. **[pre-existing]** `test_contract.py:52` — Both encoding suffixes in `test_completed_records_survive_later_errors` also leave a quote open. The test verifies delivery of the first two records, but the final exception can come solely from CSV syntax. Use bare invalid and truncated bytes after the second separator to isolate late decoding errors.

The branch’s `test_later_syntax_failure_returns_no_partial_result` covers syntax errors only. A direct invalid-byte case would also protect UTF-8 error propagation through `normalize_csv`, which passed the independent probes.