Implemented the exact deterministic solver in `arborescence.py` using Chu–Liu/Edmonds cycle contraction and exact integer arithmetic for global lexicographic tie-breaking.

Added regression tests in `test_solver.py` covering the requested behavior, validation, input preservation, and fresh results.

**Verification**
- All 12 tests pass with `make test`.
- The regression suite fails against the base implementation.
- 5,000 randomized comparisons against exhaustive search passed.
- `git diff --check` passed.

Existing tests, Makefile, and project checklist remain unchanged. All changes are uncommitted.