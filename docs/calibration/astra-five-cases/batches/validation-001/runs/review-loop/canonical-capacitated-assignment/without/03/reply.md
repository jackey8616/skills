Implemented the deterministic capacitated assignment solver in `allocation.py` using minimum-cost flow and exact integer arithmetic. It supports all three optimization objectives, input validation, and fresh results.

Added eight regression tests in `test_solver.py`.

**Verification**
- All 12 tests pass with `make test`.
- Confirmed the regression suite fails against the base implementation.
- Passed 1,500 randomized comparisons against exhaustive search.
- `git diff --check` passes.

Existing tests, Makefile, and project checks remain unchanged. All changes are uncommitted.