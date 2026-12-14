## Functional verdict

MEETS

The normalizer satisfies the functional requirement. I found no implementation bugs in either `normalize_csv` or the existing `rows` parser.

## Findings

1. **Pre-existing — Invalid UTF-8 regressions can pass for the wrong reason.** `test_contract.py:43–49`, `test_invalid_encoded_records`, and `test_contract.py:51–61`, `test_completed_records_survive_later_errors`.

   Every invalid UTF-8 fixture begins with an unmatched opening quote. Even a permissive decoder raises `CSVError` because the quoted field remains unfinished. I verified that replacing strict decoding with either `ignore` or `replace` leaves the entire suite passing.

   Use otherwise valid CSV containing invalid or truncated UTF-8, such as `b'\xff'` and `b'first,ok\n\xe2\x82'`, to isolate decoding failures.

2. **Introduced by this branch — Normalizer error tests omit UTF-8 failures.** `test_normalize.py:67–73`, `test_later_syntax_failure_returns_no_partial_result`.

   The test effectively covers CSV syntax errors, but never exercises invalid or truncated UTF-8 after a completed record. A normalizer that selectively suppresses decoding errors could pass the collected regressions. Add malformed UTF-8 suffixes in both single-chunk and split-chunk cases.

   The current implementation correctly propagates these errors, as confirmed by independent probes.

## Verification

- All 15 collected tests pass under `make test`.
- All seven new normalization tests fail against the base implementation.
- Independent malformed UTF-8 and partitioning probes pass.
- Existing tests, Makefile, project checks, and `rows` are unchanged.

The coverage gaps do not invalidate the functional verdict. The project remains unchanged with a clean working tree.