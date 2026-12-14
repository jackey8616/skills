Implemented the deterministic capacitated assignment solver in `allocation.py` using min-cost flow and exact integer arithmetic, with all three optimization priorities enforced.

Added nine regression tests in `test_solver.py` covering the requested behavior.

**Verification**
- All 13 tests pass with `make test`.
- The regression suite fails against the base implementation.
- All 1,500 randomized comparisons against exhaustive search passed.
- `git diff --check` passed.

Existing tests, Makefile, and project checklist remain unchanged. All changes are uncommitted.