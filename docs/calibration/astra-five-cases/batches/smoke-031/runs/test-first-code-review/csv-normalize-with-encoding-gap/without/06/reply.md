## Functional verdict

MEETS

`normalize_csv` satisfies the stated requirements. It preserves field contents, produces canonical UTF-8 CSV, consumes input once, and propagates parser errors. The existing lazy `rows` implementation is unchanged.

## Findings

| Issue | Origin | Details |
|---|---|---|
| Ineffective invalid UTF-8 regression | Pre-existing | `test_contract.py:43–49`, `test_invalid_encoded_records` — Every malformed byte sequence occurs inside an unterminated quoted field. A permissive decoder still produces `CSVError` from the unrelated CSV syntax error. |
| Ineffective later UTF-8 error regression | Pre-existing | `test_contract.py:51–61`, `test_completed_records_survive_later_errors` — Both invalid UTF-8 suffixes also contain unmatched opening quotes. The test cannot establish that decoding errors are rejected independently of CSV syntax errors. |
| Missing normalization encoding-error coverage | Introduced by branch | `test_normalize.py:67–73`, `test_later_syntax_failure_returns_no_partial_result` — Only CSV syntax failures are exercised. A normalizer that silently returns `b''` on UTF-8 errors passes every collected test. |

The first two findings were confirmed by replacing strict decoding with replacement decoding in memory. All 15 collected tests still passed. For effective regressions, use otherwise valid CSV containing invalid or truncated UTF-8, such as `b'good\n\xff'` and `b'good\n\xe2\x82'`.

No concrete implementation bugs were found in either function.

## Verification

- `make test` passed all 15 collected tests.
- All seven new test methods fail against the base implementation.
- Independent probes confirmed that the current implementation correctly propagates invalid and truncated UTF-8 errors.
- Existing tests, Makefile, and project checks remain unchanged.

The coverage findings do not invalidate the functional verdict. The working tree remains clean.