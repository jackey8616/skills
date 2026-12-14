Implemented the exact deterministic solver in `arborescence.py` using Chu–Liu/Edmonds cycle contraction and integer-encoded global tie-breaking.

Added regression tests in `test_solver.py` covering nested cycles, infeasibility, validation, exact costs, input preservation, fresh results, and full-size inputs.

**Verification**
- All 10 tests pass with `make test`.
- The regression suite fails against the base implementation.
- All 3,000 randomized comparisons against exhaustive search passed.

Existing tests, Makefile, and project checklist remain unchanged. All changes are uncommitted.