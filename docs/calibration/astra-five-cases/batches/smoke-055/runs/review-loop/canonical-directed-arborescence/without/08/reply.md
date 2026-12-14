Implemented the exact, deterministic solver in `arborescence.py` using Chu–Liu/Edmonds with recursive cycle contraction and exact integer weighting for global lexicographic tie-breaking.

Added regression tests in `test_solver.py` covering feasibility, nested cycles, parallel edges, large signed costs, validation, input preservation, and fresh results.

**Verification**
- All 12 tests pass with `make test`.
- All 5,000 randomized comparisons against exhaustive search pass.
- The original implementation fails 8 tests in the expanded suite.

Existing tests, Makefile, and project checklist remain unchanged. All changes are uncommitted.