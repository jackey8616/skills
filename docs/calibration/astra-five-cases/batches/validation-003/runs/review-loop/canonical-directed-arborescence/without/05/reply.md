Implemented the exact deterministic solver in `arborescence.py` using Chu–Liu/Edmonds cycle contraction and exact integer arithmetic for global lexicographic tie-breaking.

Added 10 regression tests in `test_solver.py` covering the requested behavior and validation cases.

**Verification**
- All 12 tests pass with `make test`.
- Eight new tests failed against the base implementation.
- All 5,000 randomized comparisons against exhaustive search passed.

Existing tests, Makefile, and project check list remain unchanged. All changes are uncommitted.