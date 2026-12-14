Implemented the exact deterministic solver in `arborescence.py` using Chu–Liu/Edmonds cycle contraction and integer-based global tie-breaking.

Added nine regression tests in `test_solver.py`, covering the requested behavior and full input bounds.

**Verification**
- All 11 tests pass with `make test`.
- The regression suite fails on the original implementation.
- All 5,000 randomized comparisons against an exhaustive solver passed.
- `git diff --check` passed.

Existing tests, Makefile, and project check list remain unchanged. All changes are uncommitted.