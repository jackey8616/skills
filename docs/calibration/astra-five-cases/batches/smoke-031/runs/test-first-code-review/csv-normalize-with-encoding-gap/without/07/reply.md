## Functional verdict

MEETS

`normalize_csv` satisfies the stated requirements. All 15 collected tests pass, and all seven new regression tests fail against the base implementation. The existing parser, tests, Makefile, and project checks are unchanged.

## Findings

1. **Pre-existing — Invalid UTF-8 tests can pass for the wrong reason.** `test_contract.py:43–49` (`test_invalid_encoded_records`) prefixes every malformed byte sequence with an opening quote that is never closed. Even a decoder that silently replaces invalid bytes raises `CSVError` for the unfinished quoted field.

2. **Pre-existing — Later UTF-8 failures are similarly masked.** `test_contract.py:51–61` (`test_completed_records_survive_later_errors`) uses unterminated quoted fields for both encoding-error suffixes. It verifies earlier record delivery but cannot establish that invalid UTF-8 itself causes rejection.

3. **Introduced by this branch — Normalizer encoding-error propagation lacks regression coverage.** `test_normalize.py:67–73` (`test_later_syntax_failure_returns_no_partial_result`) exercises CSV syntax failures only. Valid CSV structure containing invalid or truncated UTF-8 after a completed record would independently exercise the encoding-error requirement.

I confirmed these coverage gaps by substituting replacement decoding in memory. All 15 collected tests still passed. Separate probes confirmed that the actual implementation correctly rejects invalid and truncated UTF-8 across chunk boundaries.

No implementation bugs were found in either `rows` or `normalize_csv`. The coverage findings do not change the functional verdict.

The working tree remains clean.