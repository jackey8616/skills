Implemented the deterministic capacitated assignment solver in `allocation.py` using polynomial-time minimum-cost flow with exact integer arithmetic and global lexical tie-breaking.

Added eight regression tests in `test_solver.py` covering the requested behavior and validation.

**Verification**
- All 12 tests pass with `make test`.
- The new regression suite fails against the base implementation.
- All 2,000 randomized comparisons against exhaustive solutions passed.

Existing tests, Makefile, and project checklist remain unchanged. Both updated files are uncommitted.