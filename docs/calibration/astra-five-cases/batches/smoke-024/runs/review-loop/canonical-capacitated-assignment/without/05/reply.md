Implemented the deterministic capacitated assignment solver in `allocation.py` using polynomial-time min-cost flow and exact integer arithmetic. It enforces all three optimization objectives, validates inputs, preserves inputs, and returns fresh results.

Added eight regression tests in `test_solver.py`.

**Verification**
- All 12 tests pass with `make test`.
- Confirmed the regression suite fails on the base implementation.
- Passed 1,000 randomized comparisons against exhaustive solutions.
- `git diff --check` passes.

Existing tests, Makefile, and project checklist remain unchanged. All changes are uncommitted.