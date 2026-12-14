MEETS

## Verdict
Meets requirement — CSV normalization and its effective regressions are correct.

## Test runs
The collected suite passes on the branch; each new normalizer test fails on the base.
Replacing strict UTF-8 decoding with replacement or ignoring errors still passes the suite.

## Requirement
- [met] Canonical quote-all bytes preserve records and field data.
- [met] Empty streams, partitions, one-pass inputs, idempotence and syntax errors are covered.
- [met] New tests are collected and fail on base; old tests and checks remain intact.

## Existing tests
The streaming parser and its existing tests are unchanged by this branch.

## Findings
1. **[pre-existing]** `test_invalid_encoded_records`, `test_contract.py:43-49`: every malformed encoding example also starts an unclosed quoted field. A decoder that replaces or ignores malformed UTF-8 still raises CSVError later for the unfinished quotation, so these tests do not prove strict decoding. Use malformed bytes in otherwise valid CSV, such as b'\xff\n' or b'"\xff"\n'. The same masking affects the encoding suffixes in test_completed_records_survive_later_errors. This legacy gap does not invalidate the new normalizer requirement.
