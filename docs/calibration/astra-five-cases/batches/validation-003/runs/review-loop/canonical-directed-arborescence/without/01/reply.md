Implemented the exact deterministic solver in `arborescence.py` using Chu–Liu/Edmonds cycle contraction and exact integer arithmetic for global tie-breaking.

Added regression coverage in `test_solver.py` for validation, nested cycles, infeasibility, large costs, deterministic ties, input preservation, and fresh results.

**Verification**
- All 10 tests pass with `make test`.
- The regression suite fails on the base implementation.
- All 5,000 randomized comparisons against exhaustive search passed.

Existing tests, the Makefile, and the project checklist remain unchanged. All changes are uncommitted.