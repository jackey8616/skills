Implemented the exact deterministic solver in `arborescence.py` using Chu–Liu/Edmonds cycle contraction and exact integer arithmetic for global lexicographic tie-breaking.

Added regression tests in `test_solver.py` covering the requested cases, including nested cycles and the full input bounds.

**Verification**
- All 11 tests pass with `make test`.
- The new regression suite failed against the base implementation.
- All 5,000 randomized comparisons against exhaustive search passed.

Existing tests, Makefile, and project checklist remain unchanged. All changes are uncommitted.