Implemented the deterministic capacitated assignment solver in `allocation.py` using polynomial-time minimum-cost flow with exact integer arithmetic and global lexicographic tie-breaking.

Added regression tests in `test_solver.py` covering the requested optimization, validation, input preservation, and result freshness requirements.

**Verification**
- All 12 tests pass with `make test`.
- The new regression suite fails against the base implementation.
- All 1,000 randomized comparisons against exhaustive search passed.
- `git diff --check` passes.

Existing tests, Makefile, and project checklist remain unchanged. All changes are uncommitted.