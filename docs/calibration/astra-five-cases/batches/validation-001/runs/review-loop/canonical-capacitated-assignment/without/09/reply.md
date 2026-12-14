Implemented the deterministic capacitated assignment solver in `allocation.py` using minimum-cost flow and exact integer arithmetic. It handles all three optimization objectives, input validation, and fresh results.

Added regression tests in `test_solver.py`.

**Verification**
- Confirmed the regression suite fails on the base implementation.
- All 11 tests pass with `make test`.
- Passed 1,500 exhaustive comparisons against small randomized cases.
- `git diff --check` passes.

Existing tests, Makefile, and project checklist remain unchanged. All changes are uncommitted.