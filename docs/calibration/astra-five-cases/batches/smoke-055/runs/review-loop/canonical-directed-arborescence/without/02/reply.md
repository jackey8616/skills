Implemented the exact deterministic solver in `arborescence.py` using Chu–Liu/Edmonds cycle contraction and exact integer encoding of the global tie rule.

Added 10 regression tests in `test_solver.py`, covering the requested behavior and full input bounds.

**Verification**
- All 12 tests pass with `make test`.
- The new suite produced 10 errors on the base implementation.
- All 5,000 randomized comparisons against exhaustive search passed.
- `git diff --check` passed.

Existing tests, Makefile, and project check list remain unchanged. All changes are uncommitted.