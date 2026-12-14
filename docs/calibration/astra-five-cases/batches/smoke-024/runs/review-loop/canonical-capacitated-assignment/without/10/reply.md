Implemented the deterministic capacitated assignment solver in `allocation.py` using polynomial minimum-cost flow with exact integer arithmetic and global lexicographic tie-breaking.

Added eight regression tests in `test_solver.py` covering the requested behavior, validation, input preservation, and fresh results.

**Verification**
- All 12 tests pass with `make test`.
- Confirmed the regression suite fails on the base implementation.
- Passed 1,000 randomized comparisons against exhaustive search.

Existing tests, Makefile, and project checklist remain unchanged. All changes are uncommitted.