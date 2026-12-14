Implemented the deterministic capacitated assignment solver in `allocation.py` using polynomial-time min-cost flow and exact integer arithmetic. It enforces all three optimization objectives, validates inputs, and returns fresh results without modifying inputs.

Added seven regression tests in `test_solver.py`.

**Verification**
- Confirmed the regression suite fails against the base implementation.
- All 11 tests pass with `make test`.
- All 1,500 randomized comparisons against exhaustive search passed.

Existing tests, Makefile, and project checklist remain unchanged. All changes are uncommitted.