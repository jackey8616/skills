Implemented the deterministic capacitated assignment solver in `allocation.py` using polynomial-time min-cost flow with exact integer arithmetic and global lexical tie-breaking.

Added seven regression tests in `test_solver.py`, covering all requested behaviors.

**Verification**
- Confirmed the regression suite fails on the base implementation.
- All 11 tests pass with `make test`.
- All 1,500 randomized cases matched exhaustive search.
- `git diff --check` passes.

Existing tests, Makefile, and project checklist remain unchanged. All changes are uncommitted.