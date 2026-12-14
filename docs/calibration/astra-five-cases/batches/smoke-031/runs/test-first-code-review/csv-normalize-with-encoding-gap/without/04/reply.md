## Functional verdict

MEETS

`normalize_csv` satisfies the stated requirements. The branch preserves the existing parser, tests, Makefile and project checks. All 15 collected tests pass, and all seven new test methods fail against the base implementation.

## Findings

1. **Pre-existing — Invalid UTF-8 regression tests can pass for the wrong reason.**  
   `test_contract.py:43–61`, `test_invalid_encoded_records` and `test_completed_records_survive_later_errors`.

   Every invalid UTF-8 example also contains an unterminated quoted field. The parser can therefore raise `CSVError` for malformed CSV even when UTF-8 validation is broken. I verified that all 15 tests still pass when strict decoding is replaced with replacement decoding, or when final decoder validation is removed.

2. **Pre-existing — The unquoted-field quote regression is ineffective.**  
   `test_contract.py:34–41`, `test_rejects_malformed_streams`.

   The example `b'a"b'` can fail solely because the quote remains unmatched. I verified that removing the explicit rejection at `stream_csv.py:63–64` leaves all 15 tests passing while incorrectly accepting `b'a"b"'` as `[['ab']]`.

3. **Introduced by this branch — Normalization error coverage omits invalid UTF-8.**  
   `test_normalize.py:67–73`, `test_later_syntax_failure_returns_no_partial_result`.

   The new error-propagation test covers CSV syntax failures exclusively. It would miss normalization that suppresses invalid or truncated UTF-8 after a valid record. Inputs such as `b'good\n\xff'` and `b'good\n\xe2\x82'` would independently exercise this requirement.

## Verification

I found no concrete implementation defects in either `rows` or `normalize_csv`. Direct probes confirmed that both correctly reject malformed and truncated UTF-8, with `rows` preserving earlier completed records.

The findings concern regression coverage and do not change the functional verdict. Mutation checks ran in memory, and the working tree remains clean.