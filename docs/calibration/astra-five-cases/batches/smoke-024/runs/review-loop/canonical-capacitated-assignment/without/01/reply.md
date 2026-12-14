Implemented the deterministic capacitated assignment solver in `allocation.py` using polynomial minimum-cost flow, exact integer arithmetic, and global lexicographic tie-breaking.

Added eight regression tests in `test_assignment.py` covering the requested behavior.

**Verification**
- All 12 tests pass with `make test`.
- The new regression suite fails on the original implementation.
- The solver matched exhaustive search on 1,500 randomized small cases.

Existing tests, Makefile, and project checklist remain unchanged. All changes are uncommitted.