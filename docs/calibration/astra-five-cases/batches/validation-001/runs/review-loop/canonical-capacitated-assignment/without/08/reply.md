Implemented the deterministic capacitated assignment solver in `allocation.py` using polynomial-time minimum-cost flow and exact integer arithmetic. It respects all three optimization priorities, validates inputs, and returns fresh results.

Added nine regression tests in `test_solver.py`.

**Verification**
- All 13 tests pass with `make test`.
- The regression suite fails against the original implementation.
- Results matched exhaustive search on 2,000 randomized small cases.
- Full 40-job, 40-worker bounds passed.

Existing tests, Makefile, and project checklist remain unchanged. All changes are uncommitted.