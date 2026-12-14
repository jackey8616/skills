Implemented the exact deterministic solver in `arborescence.py` using Chu–Liu/Edmonds cycle contraction and integer-encoded global tie-breaking.

Added regression tests in `test_solver.py` covering the requested behavior, including nested cycles, validation, input preservation, and fresh results.

**Verification**
- All 10 tests pass with `make test`.
- Confirmed the regression suite fails on the base implementation.
- Matched exhaustive search on 10,000 randomly generated small graphs.
- `git diff --check` passes.

Existing tests, Makefile, and project check list remain unchanged. All changes are uncommitted.