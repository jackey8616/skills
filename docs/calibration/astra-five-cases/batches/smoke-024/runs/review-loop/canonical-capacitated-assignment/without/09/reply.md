Implemented the deterministic capacitated assignment solver in `allocation.py` using polynomial-time minimum-cost flow with exact integer arithmetic and global lexicographic tie-breaking.

Added eight regression tests in `test_solver.py` covering the requested behavior.

**Verification**
- All 12 tests pass with `make test`.
- The regression suite fails against the base implementation.
- All 1,500 randomized comparisons against exhaustive search passed.

Existing tests, Makefile, and project checklist remain unchanged. Both changed files are uncommitted.