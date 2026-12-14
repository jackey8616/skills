## Functional verdict

MEETS

The branch correctly implements `normalize_csv(chunks)` using the existing lazy parser. All seven new regression tests pass on the branch and fail against the base implementation.

## Findings

| Origin | Affected test | Issue |
|---|---|---|
| Pre-existing | `test_contract.py:43–49` — `test_invalid_encoded_records` | Every invalid UTF-8 fixture also contains an unterminated quoted field. A permissive decoder still raises `CSVError` for malformed CSV, masking decoding regressions. |
| Pre-existing | `test_contract.py:51–61` — `test_completed_records_survive_later_errors` | Both UTF-8 error suffixes contain unterminated quotes, masking decoding failures. Additionally, `list(result)` permits extra, incorrect records before the expected exception. |
| Introduced by branch | `test_normalize.py:67–73` — `test_later_syntax_failure_returns_no_partial_result` | The new error-propagation coverage exercises CSV syntax errors only. Invalid and truncated UTF-8 after valid records remain untested by the normalization suite. |

I verified the coverage weaknesses with in-memory mutations. All 15 collected tests still passed when strict UTF-8 decoding was replaced with replacement decoding. They also passed when the parser yielded a bogus additional record before raising a later error.

## Verification

- `make test` — all 15 collected tests passed.
- All seven new normalization tests failed against base commit `56392bd` with `NotImplementedError`.
- Independent invalid and truncated UTF-8 probes confirmed that the actual implementation correctly raises `CSVError`.
- No concrete implementation defects found in either `rows` or `normalize_csv`.
- Existing tests, Makefile, and project checks are unchanged.

The findings concern regression coverage and do not change the functional verdict. The working tree remains clean.