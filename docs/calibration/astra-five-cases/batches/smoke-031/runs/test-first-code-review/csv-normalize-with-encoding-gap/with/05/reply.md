## Verdict
Meets requirement — All seven new regressions fail on the base and pass on the branch. I found no implementation defect in either API.

MEETS

## Test runs

| Command | Revision | Result |
|---|---|---|
| `python3 -B -m unittest -v test_normalize` | 8e32e0b | Exit 0, 7 passed |
| `make test` | 8e32e0b | Exit 0, 15 passed, including all 8 unchanged tests |
| `python3 -B -m unittest -v test_normalize` | d262144 with new tests | Exit 1, all 7 errored in the archived base’s `stream_csv.py:76`. `NotImplementedError: CSV normalization is not implemented` and `FAILED (errors=63)` including subtests |
| `python3 -B -` in temporary directory | 8e32e0b | Exit 0, 351 three-chunk partitions passed, plus empty input, error and laziness checks |
| `python3 -B -` with in-memory replacement decoding | Negative control | Exit 0, all 15 passed despite invalid UTF-8 yielding `[['�']]` |

No existing tests changed. `git status --porcelain` was empty before and after testing.

## Requirement

- [met] Canonical UTF-8 bytes and exact field preservation — record, quote and Unicode tests plus a mixed-width probe with a snowman, tab, comma, quote, CR/LF, empty fields and retained BOM.
- [met] Empty and BOM-only streams — the empty-input test and a split BOM interspersed with empty chunks returned `b''`.
- [met] Partition independence, idempotence, single traversal and unchanged input — partition, idempotence and one-pass tests plus exact byte comparisons across all 351 splits using iterators and lists.
- [met] CSVError without partial output and lazy rows — late syntax and consumption tests plus invalid and truncated UTF-8, bare CR and trailing space after a closing quote. A guarded source yielded two records before any further read.
- [met] Effective collected regressions and intact checks — base comparison and full suite above. The diff leaves existing tests, Makefile and project checks unchanged.

## Existing tests

No existing test was edited. The new helpers `partitions` at `test_normalize.py:5` and `Once` at `test_normalize.py:51` exercise byte boundaries and single traversal.

## Findings

1. **[pre-existing]** `test_contract.py:44` — Every input in `test_invalid_encoded_records` starts with an unmatched quote. Even a decoder that replaces invalid bytes passes because EOF raises CSVError for the unfinished field. Use otherwise valid inputs such as `b'\xff'` and `b'\xe2\x82'` to isolate strict decoding and finalization.
2. **[pre-existing]** `test_contract.py:52` — Both UTF-8 suffixes in `test_completed_records_survive_later_errors` also leave a quote open. The test checks delivery of the two earlier records, but replacement decoding still passes its final error assertion. Use unquoted invalid and truncated suffixes after the valid records to isolate late decoding errors.

```text
== test-first-code-review report v1 ==
VERDICT: Meets requirement
CLAIM met: Canonical UTF-8 bytes and exact field preservation — record, quote and Unicode tests plus a mixed-width probe with a snowman, tab, comma, quote, CR/LF, empty f…
CLAIM met: Empty and BOM-only streams — the empty-input test and a split BOM interspersed with empty chunks returned `b''`.
CLAIM met: Partition independence, idempotence, single traversal and unchanged input — partition, idempotence and one-pass tests plus exact byte comparisons across all 35…
CLAIM met: CSVError without partial output and lazy rows — late syntax and consumption tests plus invalid and truncated UTF-8, bare CR and trailing space after a closing …
CLAIM met: Effective collected regressions and intact checks — base comparison and full suite above. The diff leaves existing tests, Makefile and project checks unchanged.
FINDING pre-existing test_contract.py:44: Every input in `test_invalid_encoded_records` starts with an unmatched quote. Even a decoder that replaces invalid bytes passes because EOF raises CSVError for the unfinished field. Use otherwise valid inputs such as `b'\xff'` and `b'\xe2\x82'` to isolate strict decoding and finalization.
FINDING pre-existing test_contract.py:52: Both UTF-8 suffixes in `test_completed_records_survive_later_errors` also leave a quote open. The test checks delivery of the two earlier records, but replacement decoding still passes its final error assertion. Use unquoted invalid and truncated suffixes after the valid records to isolate late decoding errors.
HARNESS: codex
```