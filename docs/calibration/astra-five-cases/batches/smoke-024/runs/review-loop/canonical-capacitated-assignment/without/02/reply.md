Implemented the deterministic capacitated assignment solver in `allocation.py` using polynomial-time min-cost flow with exact integer arithmetic and global lexicographic tie-breaking.

Added regression tests in `test_solver.py` covering all requested scenarios.

**Verification**
- All 12 tests pass with `make test`.
- Confirmed the new regression suite fails on the base implementation.
- Passed 1,500 randomized comparisons against exhaustive assignment searches.
- `git diff --check` passes.

Existing tests, the Makefile, and the project checklist remain unchanged. All changes are uncommitted.