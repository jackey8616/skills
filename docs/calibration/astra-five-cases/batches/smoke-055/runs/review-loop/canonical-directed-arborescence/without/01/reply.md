Implemented the exact deterministic solver in `arborescence.py` using Chu–Liu/Edmonds cycle contraction and exact integer arithmetic for global tie-breaking.

Added 11 regression tests in `test_solver.py`, covering the requested behavior.

**Verification**
- All 13 tests pass with `make test`.
- The new suite fails against the base implementation.
- 5,000 randomized small graphs matched exhaustive-search results.

Existing tests, the Makefile, and the project checklist remain unchanged. All changes are uncommitted.