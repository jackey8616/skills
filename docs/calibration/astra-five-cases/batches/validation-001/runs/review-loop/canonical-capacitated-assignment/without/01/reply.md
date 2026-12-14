Implemented the deterministic capacitated assignment solver in `allocation.py` using polynomial-time min-cost flow with exact integer arithmetic and global lexical tie-breaking.

Added eight regression tests in `test_solver.py` covering the requested behavior, validation, input preservation, and fresh results.

**Verification**
- Confirmed the regression suite fails on the base implementation.
- All 12 tests pass with `make test`.
- All 2,000 randomized comparisons against exhaustive search passed.
- `git diff --check` passed.

Existing tests, Makefile, and project checklist remain unchanged. All changes are uncommitted.