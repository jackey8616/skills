## Findings

1. **Pre-existing — `test_contract.py:43–49`, `test_invalid_encoded_records`.** Every invalid UTF-8 fixture also contains an unterminated quoted field. A parser that silently replaces or discards invalid bytes still raises `CSVError` for the unfinished quote. Consequently, this test cannot detect broken UTF-8 validation.

2. **Pre-existing — `test_contract.py:51–61`, `test_completed_records_survive_later_errors`.** Both UTF-8 error suffixes have the same unterminated-quote problem. The test verifies that earlier records survive syntax errors, but cannot independently establish that later decoding errors are detected.

3. **Introduced by this branch — `test_normalize.py:67–73`, `test_later_syntax_failure_returns_no_partial_result`.** The new error-propagation coverage exercises CSV syntax failures exclusively. It misses invalid and truncated UTF-8 following valid records, leaving that normalization requirement without effective regression coverage.

I confirmed these coverage gaps by substituting `replace` and `ignore` for strict decoding in memory. All 15 collected tests passed under both defective variants.

## Functional verdict

MEETS

`normalize_csv` correctly implements canonical quoting, escaping, UTF-8 encoding, record termination, content preservation, partition independence, idempotence, single-pass consumption, and error propagation. The existing `rows` implementation remains unchanged and lazy. I found no implementation bugs against the documented contract.

## Verification

- All 15 collected tests pass with `make test`.
- All seven new test methods fail against the base implementation.
- Independent malformed and truncated UTF-8 checks pass with the actual implementation.
- Existing tests, Makefile, and project checks are unchanged.
- The working tree remains clean.