Implemented the deterministic integer minimum-cost flow solver in `flow.py`, including lower bounds, negative-cost circulations, exact arithmetic, lexicographic tie-breaking, and input validation.

Added 12 regression tests in `test_bounded_flow.py`.

**Verification**
- All 15 tests pass with `make test`.
- The new suite fails against the base implementation.
- All 5,000 randomized comparisons against exhaustive search passed.
- `git diff --check` passes.

Existing tests, Makefile, and project checks remain unchanged. All changes are uncommitted.