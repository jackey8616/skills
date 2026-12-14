Implemented the exact deterministic solver in `arborescence.py` using Chu–Liu/Edmonds cycle contraction and exact integer weights for global lexicographic tie-breaking.

Added 10 regression tests in `test_solver.py` covering the requested behavior, validation, and full input bounds.

Verification:
- All 12 tests pass with `make test`.
- The new suite fails on the base implementation.
- All 5,000 randomized comparisons against an exhaustive reference solver passed.
- `git diff --check` passes.

Existing tests, Makefile, and project checklist remain unchanged. All changes are uncommitted.