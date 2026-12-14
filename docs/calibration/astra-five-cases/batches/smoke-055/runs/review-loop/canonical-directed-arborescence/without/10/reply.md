Implemented the exact deterministic solver in `arborescence.py` using Chu–Liu/Edmonds cycle contraction and integer-encoded global tie-breaking.

Added nine regression tests in `test_solver.py` covering the requested behavior, including nested cycles, validation, input preservation, and full input bounds.

**Verification**
- All 11 tests pass with `make test`.
- Eight regressions failed against the base implementation.
- 3,000 randomized comparisons against exhaustive search passed.
- `git diff --check` passed.

Existing tests, Makefile, and project checklist remain unchanged. All changes are uncommitted.