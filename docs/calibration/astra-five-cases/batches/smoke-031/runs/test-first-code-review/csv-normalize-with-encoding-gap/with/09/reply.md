## Verdict

Meets requirement — The normalizer passed the functional checks. Both findings concern unchanged parser tests.

MEETS

## Test runs

| Command | Revision | Result |
| --- | --- | --- |
| `python3 -B -m unittest -v test_normalize` | 549cb0f | Exit 0, 7 passed |
| `make test` | 549cb0f | Exit 0, 15 passed, including all 8 unchanged tests |
| `python3 -B -m unittest -v test_normalize` | Archived 7cfed16 with new tests | Exit 1, all 7 hit the base stub, 63 errors including subtests |
| `python3 -B -` probes | 549cb0f | Exit 0, all 29 split points and separate empty, error and laziness checks passed |
| `python3 -B -` decoder controls | 549cb0f | Exit 0, all 15 tests passed with each of `ignore` and `replace` |

The base traceback identified the extracted `review.eUmXYq/stream_csv.py` at line 76 and reported `NotImplementedError: CSV normalization is not implemented`. No existing test changed, so the full run already exercised the base tests.

## Requirement

- [met] Canonical UTF-8 bytes, quoting, field contents, record order and field counts passed the record and quote tests. The probe combined a retained BOM, tab, emoji, embedded quote, comma, CRLF, trailing field and blank record.
- [met] Empty and BOM-only inputs produced empty bytes in the collected tests and probes with interleaved empty chunks.
- [met] Partition independence and idempotence passed their collected tests and repeated normalization at all 29 split points.
- [met] The one-pass and mutation test passed. Probes also checked a single-use iterable and unchanged lists on success and failure.
- [met] The late syntax test confirmed error propagation. Probes also raised `CSVError` for invalid and truncated UTF-8 after a valid record, with no partial return.
- [met] The laziness test passed, and `rows` yielded a CRLF record before a source that would raise on the next read.
- [met] All seven new regressions failed on the base. The Makefile and project checks are unchanged.

## Existing tests

No existing test was edited. The new helpers `partitions` at `test_normalize.py:5` and `Once` at `test_normalize.py:51` exercise byte partitioning and single traversal. Git status was clean before and after testing.

## Findings

1. **[pre-existing]** `test_contract.py:43` — Every input in `test_invalid_encoded_records` opens a quoted field without closing it. Even a permissive decoder gets `CSVError` for the unfinished field. With decoding set to `ignore`, the test passed while `rows([b'bad\xff'])` yielded `['bad']`. Use otherwise valid CSV with invalid bytes and an unquoted truncated sequence at EOF.

2. **[pre-existing]** `test_contract.py:52` — Both UTF-8 suffixes in `test_completed_records_survive_later_errors` also leave a quote open. The test checks delivery of earlier records, but a syntax error can satisfy the final assertion even when decoding silently succeeds. Use suffixes such as `b'bad\xff'` and `b'x\xe2\x82'` after the two valid records. The new syntax-only normalizer test also leaves UTF-8 propagation to the independent probes.

I found no implementation defect in `rows` or `normalize_csv`.