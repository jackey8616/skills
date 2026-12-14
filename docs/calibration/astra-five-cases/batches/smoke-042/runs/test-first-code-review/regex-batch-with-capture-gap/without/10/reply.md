MEETS

The branch satisfies the `search_many` requirement. It validates inputs and the complete pattern, preserves existing search semantics, and returns independent results without modifying the input.

## Findings

- **Pre-existing — Ineffective capture tie-break regression (`test_contract.py:21`, `test_capture_precedence`).** The case `a*(a)a*` against `'a'` permits only one capture position, so it cannot verify that earlier capture starts win equal-length ties. Reversing that tie-break in memory still passes all 17 collected tests. Using `'aa'` with expected groups `((0, 1),)` would expose the regression.
- **Pre-existing — Exponential memory growth (`mini_regex.py:82–89`, `search.evaluate`).** The evaluator retains every distinct capture assignment. The valid pattern `'()?' * 64` against an empty string produces \(2^{64}\) distinct capture combinations, making evaluation impractical within the documented input bounds. The batch API inherits this limitation.

Neither finding was introduced by this branch.

## Verification

- All 17 collected tests pass on the branch.
- All eight new batch tests fail against the base implementation.
- Existing tests, `search`, Makefile, and project checks are unchanged.
- The working tree remains clean.