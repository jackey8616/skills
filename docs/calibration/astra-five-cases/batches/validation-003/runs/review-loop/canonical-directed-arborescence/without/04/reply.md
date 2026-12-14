Implemented the exact deterministic solver in `arborescence.py` using Chu–Liu/Edmonds cycle contraction and integer-encoded global tie-breaking.

Added eight regression tests in `test_solver.py` covering the requested behavior, including nested cycles, validation, arbitrary-size costs, input preservation, and fresh results.

**Verification**
- All 10 tests pass with `make test`.
- The new suite fails on the base implementation.
- All 2,000 additional randomized comparisons against an exhaustive solver passed.
- `git diff --check` passes.

Existing tests, Makefile, and project checklist remain unchanged. All changes are uncommitted.