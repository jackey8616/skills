Implemented the exact, deterministic solver in `arborescence.py` using Chu–Liu/Edmonds cycle contraction and exact integer arithmetic for global tie-breaking.

Added regression tests in `test_solver.py` covering validation, reachability, nested cycles, tie-breaking, input preservation, fresh results, and maximum input sizes.

**Verification**
- All 11 tests pass with `make test`.
- Six regression tests fail against the base implementation.
- All 5,000 randomized comparisons against exhaustive search passed.

Existing tests, Makefile, and project checklist remain unchanged. All changes are uncommitted.