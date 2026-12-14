Implemented the deterministic minimum-cost flow solver in `flow.py`, including lower bounds, negative costs, beneficial circulations, exact integer arithmetic, lexicographic tie-breaking, and input validation.

Added regression tests in `test_bounded_flow.py`.

**Verification**
- All 13 tests pass with `make test`.
- The new tests failed against the base implementation.
- All 5,000 randomized small graphs matched exhaustive search.
- `git diff --check` passes.

Existing tests, Makefile, and project checks remain unchanged. All changes are uncommitted.