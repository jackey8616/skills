Implemented the deterministic capacitated assignment solver in `allocation.py` using polynomial-time minimum-cost flow and exact integer arithmetic.

Added eight regression tests in `test_solver.py` covering the requested edge cases, validation, input preservation, and fresh results.

Verification:
- The new regression suite fails against the original implementation.
- All 12 tests pass with `make test`.
- 1,000 randomized comparisons against exhaustive search pass.
- `git diff --check` passes.

Existing tests, Makefile, and project check list remain unchanged. All changes are uncommitted.