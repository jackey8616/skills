## Functional verdict

MEETS

`normalize_csv` satisfies the requested behavior. It consumes `rows` once, preserves field contents, produces canonical UTF-8 bytes, and propagates parser errors without returning partial output. The existing parser remains unchanged and lazy.

## Findings

| Origin | Affected test | Finding |
|---|---|---|
| Pre-existing | `test_contract.py:43–49` — `test_invalid_encoded_records` | Every invalid UTF-8 fixture also contains an unterminated quoted field. The test passes even when decoding incorrectly accepts malformed bytes because CSV syntax independently raises `CSVError`. |
| Pre-existing | `test_contract.py:51–61` — `test_completed_records_survive_later_errors` | Both UTF-8 error suffixes have the same unterminated-quote problem. Consequently, these cases cannot establish that decoding errors are detected after completed records. |
| Introduced by branch | `test_normalize.py:67–73` — `test_later_syntax_failure_returns_no_partial_result` | The new error regression covers malformed CSV syntax but omits invalid and truncated UTF-8. A normalizer that silently accepts decoding errors could pass the collected suite. |

I confirmed the coverage gaps through in-memory mutation testing. All 15 tests still passed when strict decoding was replaced with replacement decoding, and separately when decoder finalization was removed. Inputs such as `b'good,record\n\xff'` and `b'good,record\n\xe2\x82'` would expose these regressions without an independent CSV syntax error.

I found no concrete implementation defect in either `rows` or `normalize_csv`.

## Verification

- All 15 collected tests pass on the branch.
- All seven new normalization tests fail against the base implementation with `NotImplementedError`.
- Existing tests, Makefile, and project checks are unchanged.
- The working tree remains clean.

The coverage findings do not invalidate the functional verdict.