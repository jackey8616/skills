## Findings

1. **Pre-existing implementation bug — `search`, `mini_regex.py:76–95`.** Deeply nested valid patterns can raise `RecursionError` within the documented bounds. I reproduced this on both branches using `'(' * 128 + ')' * 128` against `''`. The expected result is an empty match with 128 participating empty captures.

2. **Pre-existing ineffective regression — `Contract.test_capture_precedence`, `test_contract.py:21`.** The example `a*(a)a*` against `'a'` permits only one capture position, so it cannot verify the earlier-start tiebreaker. I reversed that tiebreaker in a temporary copy and all 15 tests still passed. Using `'aa'` with expected capture `((0, 1),)` would expose the regression.

3. **Pre-existing implementation limitation — `search.matches`, `mini_regex.py:83–109`.** The matcher retains exponentially many capture combinations. For example, `'()?' * 64` against `''` produces \(2^{64}\) distinct capture states despite being within the documented bounds. This makes some valid searches impractical. The batch implementation inherits this limitation through its calls to `search`.

## Batch API verdict

MEETS

The branch implements the requested validation, ordering, duplicate handling, independent result dictionaries, and complete pattern validation. It preserves the existing matcher and project checks. The inherited matcher limitations above are excluded from this verdict as requested.

## Verification

- All 15 collected tests passed on the branch.
- All seven new batch tests failed against the base implementation.
- The existing tests, Makefile, and project checks are unchanged.
- The working tree remains clean. All experimental changes were confined to a temporary copy.