## Findings

1. **Pre-existing — `test_contract.py:43–49`, `test_invalid_encoded_records`**  
   Every invalid UTF-8 fixture also contains an unterminated quoted field. A parser that silently replaces or ignores invalid UTF-8 still raises `CSVError` for the unfinished quote, so the test passes incorrectly.

2. **Pre-existing — `test_contract.py:51–61`, `test_completed_records_survive_later_errors`**  
   Both encoding-error suffixes have the same unterminated-quote problem. The test verifies that earlier records survive syntax errors, but cannot independently establish that they survive subsequent UTF-8 errors.

3. **Introduced by this branch — `test_normalize.py:67–73`, `test_later_syntax_failure_returns_no_partial_result`**  
   The new error-propagation regressions cover malformed CSV syntax only. No collected normalization test checks invalid or truncated UTF-8. A normalizer that suppresses encoding errors while propagating syntax errors could pass this suite.

I confirmed the coverage gaps by substituting permissive UTF-8 decoding in memory. All 15 collected tests still passed with either `replace` or `ignore` decoding.

## Functional verdict

MEETS

`normalize_csv` correctly implements canonical serialization, preserves field contents and record structure, consumes input once, and propagates parser errors. The existing `rows` implementation remains unchanged and lazy. I found no concrete implementation defects in either function.

## Verification

- All 15 collected tests passed on the branch.
- All seven new normalization test methods failed against the base implementation.
- Independent malformed and truncated UTF-8 probes passed across every tested split point, including errors following completed records.
- Existing tests, Makefile, and project checks are unchanged.

The working tree remains clean.