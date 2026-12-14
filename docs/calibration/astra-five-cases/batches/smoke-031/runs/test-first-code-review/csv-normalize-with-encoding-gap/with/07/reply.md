## Verdict
Meets requirement — the normalizer passed all checks. Both findings concern unchanged parser tests.

MEETS

## Test runs

| Command | Revision | Result |
| --- | --- | --- |
| `python3 -B -m unittest -v test_normalize` | 278d6d3 | Exit 0, 7 passed |
| `make test` | 278d6d3 | Exit 0, 15 passed, including all 8 unchanged tests |
| `python3 -B -m unittest -v test_normalize` | 3880402 with new tests | Exit 1, all 7 errored, `FAILED (errors=63)` including subtests |
| `python3 -B -` in a temporary directory | Working tree | Exit 0, 34 splits, empty and BOM-only streams, 12 error cases and lazy reads passed |
| `python3 -B -` with unittest discovery and two in-memory parser mutations | Working tree | Exit 0, all 15 passed separately with each defect |

The base traceback confirmed the extracted module at `review.RMCkRx/stream_csv.py:76` raised `NotImplementedError: CSV normalization is not implemented`.

## Requirement

- [met] Canonical UTF-8 bytes, escaping, field contents, counts and order passed the record, quote and Unicode tests and a mixed probe with two BOMs, tabs, emoji, embedded CRLF, a blank record and a trailing comma.
- [met] Empty and BOM-only input, partition independence and idempotence passed the corresponding tests and probes with empty chunks and every split of the mixed input.
- [met] Single traversal and unchanged input passed the one-pass test, a guarded iterable and list comparisons on success and failure.
- [met] Late errors propagate without partial output. The syntax regression passed, as did independent checks for malformed CSV and invalid or truncated UTF-8.
- [met] The lazy consumption test and a source that raises on read-ahead confirmed streaming. Only the normalizer and its new tests changed. Both Git status checks were clean.

## Existing tests

No existing test, Makefile or project check changed. The new `partitions` and `Once` helpers exercise byte boundaries and single traversal.

## Findings

1. **[pre-existing]** `test_contract.py:43` — `test_invalid_encoded_records` and the UTF-8 cases in `test_completed_records_survive_later_errors` (line 52) start every invalid sequence inside an unclosed quote. EOF alone triggers CSVError. Switching decoding to replacement let all 15 tests pass while bare `b'\xff'` produced `['�']`. Use otherwise valid CSV with invalid bytes and an unquoted truncated sequence at EOF.

2. **[pre-existing]** `test_contract.py:40` — `test_rejects_malformed_streams` and `test_completed_records_survive_later_errors` (lines 60–61) exhaust the iterator inside `assertRaises`. They discard any invalid record yielded before the exception. Emitting `['spurious']` before raising on an unfinished record still passed all 15 tests. Require the next `next()` call to raise immediately.

No implementation bugs or branch-introduced regression defects were found. The project remains unchanged.