Implemented the deterministic minimum-cost flow solver in `flow.py`, with lower bounds, negative costs and circulations, exact integer arithmetic, lexicographic tie-breaking, and input validation.

Added 13 regression tests in `test_bounded_flow.py`.

**Verification**
- All 16 tests pass with `make test`.
- The new suite fails against the base implementation.
- All 5,000 randomized comparisons against exhaustive search passed.
- `git diff --check` passes.

Existing tests, Makefile, and project checks remain unchanged. Changes are uncommitted.