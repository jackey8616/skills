## Functional verdict

MEETS

`normalize_csv` satisfies the normalization requirement. It preserves field contents, produces canonical UTF-8 bytes, consumes the input once, and propagates parser errors without returning partial output. The existing `rows` implementation, tests, Makefile, and project checks remain unchanged.

## Findings

| Origin | Affected test | Finding |
|---|---|---|
| Pre-existing | `test_contract.py:43-49` — `test_invalid_encoded_records` | Every invalid UTF-8 fixture also contains an unterminated quoted field. The parser can accept invalid encoding and still raise `CSVError` for malformed CSV, allowing this test to pass incorrectly. |
| Pre-existing | `test_contract.py:51-61` — `test_completed_records_survive_later_errors` | Both encoding-error suffixes also begin with an unmatched quote. The test therefore fails to independently establish that invalid or truncated UTF-8 triggers an error after completed records. |
| Introduced by branch | `test_normalize.py:67-73` — `test_later_syntax_failure_returns_no_partial_result` | The new error-propagation coverage exercises CSV syntax errors exclusively. A normalizer that silently returns `b''` on UTF-8 errors passes the entire suite. Add syntactically valid records containing invalid and truncated UTF-8 after a valid record. |

The branch finding is a coverage gap. The implementation itself correctly propagates encoding errors.

## Verification

- **15/15** collected tests passed with `make test`.
- **7/7** new normalization tests failed against the base implementation.
- All 15 tests still passed with strict decoding replaced by permissive decoding, or with decoder finalization removed, confirming the pre-existing coverage defects.
- Independent invalid and truncated UTF-8 probes passed across every tested byte split, including preservation of earlier completed records.

I found no concrete implementation defects in either `rows` or `normalize_csv`. The working tree remains clean.