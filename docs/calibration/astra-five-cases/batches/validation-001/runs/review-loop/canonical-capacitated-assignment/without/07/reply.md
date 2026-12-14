Implemented the deterministic capacitated assignment solver in `allocation.py` using minimum-cost flow and exact integer arithmetic. It handles all three optimization objectives, input validation, input preservation, and fresh results.

Added eight regression tests in `test_solver.py`.

**Verification**
- All 12 tests pass with `make test`.
- Confirmed the regression suite fails against the base implementation.
- Matched exhaustive search on 1,000 randomized cases.
- Passed the dense 40-job, 40-worker test.

Existing tests, Makefile, and project check list remain unchanged. All changes are uncommitted.