## Functional verdict

MEETS

`normalize_csv` satisfies the functional requirement. The existing `rows` implementation remains unchanged and retains its streaming behavior.

## Findings

| Origin | Affected test | Finding |
|---|---|---|
| Pre-existing | `test_contract.py:43–49` — `test_invalid_encoded_records` | Every malformed UTF-8 fixture also contains an unterminated quoted field. A permissive decoder still raises `CSVError` for malformed CSV, allowing the test to pass without enforcing strict UTF-8 decoding. |
| Pre-existing | `test_contract.py:51–61` — `test_completed_records_survive_later_errors` | Both UTF-8 error suffixes have the same unterminated-quote problem. The test verifies delivery of earlier records but cannot establish that subsequent invalid UTF-8 is rejected. |
| Branch-introduced coverage gap | `test_normalize.py:67–73` — `test_later_syntax_failure_returns_no_partial_result` | The new error-propagation regression covers CSV syntax failures only. It would miss a normalizer that silently accepts invalid or truncated UTF-8. Add otherwise valid suffixes such as `b'\xff'` and `b'\xe2\x82'`. |

I confirmed the first two findings through in-memory mutation testing. All 15 collected tests still pass when strict decoding is replaced with `replace` or `ignore`, or when decoder finalization is removed.

I found no implementation defects in either `rows` or `normalize_csv`.

## Verification

- All 15 collected tests pass on the branch.
- All seven new normalization tests fail against the base implementation.
- Independent invalid and truncated UTF-8 probes pass on the branch, including errors following completed records.
- Existing tests, Makefile, and project checks are unchanged.

The coverage gaps do not invalidate the functional verdict. The working tree remains clean.