## Verdict
Meets requirement — The normalizer passed the functional checks. I found two pre-existing test weaknesses and no implementation defect.

MEETS

## Test runs

| Command | Revision | Result |
| --- | --- | --- |
| `python3 -B -m unittest -v test_normalize` | 3536f0a | Exit 0, 7 passed |
| `make test` | 3536f0a | Exit 0, 15 passed, including all 8 unchanged tests |
| `python3 -B -m unittest -v test_normalize` | Extracted 3783c4a, import path verified | Exit 1, all 7 errored including subtests, `FAILED (errors=63)` with `NotImplementedError: CSV normalization is not implemented` |
| `python3 -B -` functional probes | 3536f0a | Exit 0, 26 splits passed, plus empty input, error and laziness checks |
| `python3 -B -` with replacement decoding and unittest discovery | Temporary copy of 3536f0a | Exit 0, all 15 still passed despite invalid UTF-8 being accepted |

## Requirement

- [met] The record, quoting, Unicode and empty-input tests verified canonical bytes. Probes combined a retained BOM, emoji, comma, CRLF, quote, tab, trailing empty field and unequal record widths. Empty chunks and a split BOM alone produced empty bytes.
- [met] Partition, idempotence and one-pass tests passed. Every split produced identical bytes on repeated normalization and preserved the input list.
- [met] The late syntax test and independent probes confirmed that syntax errors and invalid or truncated UTF-8 raise `CSVError` without returning partial output. The laziness test and a source that raises on read-ahead confirmed `rows` yields available records first.
- [met] All seven regressions failed on the base and passed on the branch. The diff preserved the Makefile and project checks.

## Existing tests

No existing test changed. New helpers `partitions` at `test_normalize.py:5` and `Once` at `test_normalize.py:51` exercise byte boundaries and single traversal. Git status was clean before and after testing.

## Findings

1. **[pre-existing]** `test_contract.py:43` — Every input in `test_invalid_encoded_records` opens a quoted field and never closes it. The unfinished field alone raises `CSVError`, so the test passes even with replacement decoding. Use otherwise valid CSV such as `b'a,\xff'` and `b'a,\xe2\x82'` to isolate strict decoding.

2. **[pre-existing]** `test_contract.py:52` — Both UTF-8 suffixes in `test_completed_records_survive_later_errors` have the same unmatched quote. The test verifies delivery of earlier rows but accepts a later syntax error even if decoding silently replaces or drops bad bytes. Use bare `b'\xff'` and `b'\xe2\x82'` after the second record so only decoding can trigger the expected error.