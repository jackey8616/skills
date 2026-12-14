Implemented the deterministic capacitated assignment solver in `allocation.py` using polynomial-time minimum-cost flow with exact integer arithmetic and global lexicographic tie-breaking.

Added regression tests in `test_solver.py` covering the requested optimization, validation, and input-preservation cases.

**Verification**
- All 12 tests pass with `make test`.
- The new regression suite fails against the original implementation.
- All 1,000 randomized comparisons against exhaustive search passed.

Existing tests, Makefile, and project checklist remain unchanged. Both files are uncommitted in the working tree.