Implemented the exact deterministic solver in `arborescence.py` using Chu–Liu/Edmonds cycle contraction and exact integer encoding for global lexicographic ties.

Added regression tests in `test_solver.py` covering the requested cases, including nested cycles, validation, input preservation, fresh results, and maximum input sizes.

**Verification**
- All 10 tests pass with `make test`.
- The regression suite fails against the base implementation as required.
- All 5,000 randomized comparisons against exhaustive search passed.

Existing tests, Makefile, and project checklist remain unchanged. All changes are uncommitted.