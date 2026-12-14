Implemented the exact deterministic solver in `arborescence.py` using polynomial-time Chu–Liu/Edmonds cycle contraction and exact integer arithmetic for global tie-breaking.

Added regression tests in `test_solver.py` covering the requested behavior, including nested cycles, validation, input preservation, and fresh results.

**Verification**
- Confirmed the new suite fails on the base implementation.
- All 11 tests pass with `make test`.
- Passed 5,000 randomized comparisons against an exhaustive reference solver.

Existing tests, Makefile, and project checklist remain unchanged. All changes are uncommitted.