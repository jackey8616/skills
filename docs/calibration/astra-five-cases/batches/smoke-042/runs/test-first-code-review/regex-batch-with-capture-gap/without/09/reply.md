## Findings

- **Pre-existing — `Contract.test_capture_precedence` (`test_contract.py:21`).** The case `a*(a)a*` against `'a'` has only one possible capture position, so it cannot verify the earlier-start tie-breaker. I reversed that tie-breaker in memory and all 17 tests still passed. Using `'aa'` with expected capture `((0, 1),)` would detect the regression.
- **Pre-existing — `search.evaluate` (`mini_regex.py:82–89`).** The matcher retains every distinct capture combination, causing exponential memory growth for valid patterns such as `'()?' * 64` against `''`. I confirmed that 14 optional groups already produce 16,384 states. The 64-group example requires \(2^{64}\) states despite being within the documented bounds, making completion impractical.

Neither finding was introduced by this branch. I found no branch-specific implementation bug or ineffective new regression test.

## Functional verdict

MEETS

`search_many` satisfies the batch API requirement independently of the pre-existing findings. It validates inputs and grammar, accepts ordinary subclasses, preserves order and matcher semantics, returns independent dictionaries and fresh lists, and leaves inputs unchanged.

## Verification

- All 17 collected tests pass with `make test`.
- All eight new batch tests fail against the base implementation.
- Existing `search`, tests, Makefile and project checks are unchanged.
- The working tree remains clean.