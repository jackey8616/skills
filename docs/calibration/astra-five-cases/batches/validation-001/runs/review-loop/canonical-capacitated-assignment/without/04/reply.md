Implemented the deterministic capacitated assignment solver in `allocation.py` using polynomial-time minimum-cost flow and exact integer arithmetic.

Added eight regression tests in `test_solver.py` covering the requested optimization, validation, and input-preservation requirements.

**Verification**
- Confirmed the regression suite fails on the base implementation.
- All 12 tests pass with `make test`.
- Passed 1,000 randomized comparisons against exhaustive search.
- `git diff --check` passes.

Existing tests, Makefile, and project checklist remain unchanged. All changes are uncommitted.