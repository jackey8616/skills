Implemented the deterministic capacitated assignment solver in `allocation.py` using polynomial-time minimum-cost flow and exact integer arithmetic.

Added eight regression tests in `test_assignment.py` covering optimization priorities, validation, input preservation, and fresh results.

**Verification**
- All 12 tests pass with `make test`.
- Confirmed the regression suite fails against the base implementation.
- Passed 1,500 randomized comparisons against exhaustive search.

Existing tests, Makefile, and project checklist remain unchanged. All changes are uncommitted.