Implemented the deterministic capacitated assignment solver in `allocation.py` using polynomial-time minimum-cost flow with exact integer arithmetic and global lexicographic tie-breaking.

Added eight regression tests in `test_assignment.py` covering the requested behaviors.

Verification:
- All 12 tests pass with `make test`.
- The regression suite failed against the original implementation.
- All 1,000 randomized comparisons against exhaustive search passed.

Existing tests, Makefile, and project checklist remain unchanged. Both modified and new files are uncommitted.