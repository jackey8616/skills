Implemented the exact deterministic solver in `arborescence.py` using Chu–Liu/Edmonds cycle contraction and integer-encoded global tie-breaking.

Added regression tests in `test_solver.py` covering the requested behavior, validation, input preservation, and fresh results.

- All 11 tests pass with `make test`.
- The regression suite fails on the base implementation.
- 5,000 randomized comparisons against exhaustive search passed.

Existing tests, Makefile, and project check list remain unchanged. All changes are uncommitted.