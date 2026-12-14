Implemented the exact deterministic solver in `arborescence.py` using Chu–Liu/Edmonds cycle contraction and exact integer arithmetic for global signature tie-breaking.

Added `test_solver.py` covering validation, infeasibility, nested cycles, parallel edges, large costs, deterministic ties, input preservation, fresh results, and full input bounds.

**Verification**
- All 12 tests pass with `make test`.
- The new regression suite fails on the base implementation.
- All 5,000 randomized comparisons against an exhaustive reference solver passed.

Existing tests, Makefile, and project check list remain unchanged. All changes are uncommitted.