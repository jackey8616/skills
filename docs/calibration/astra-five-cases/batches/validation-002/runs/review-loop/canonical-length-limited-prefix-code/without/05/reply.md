Implemented the exact, deterministic solver in `codebook.py` using polynomial-time dynamic programming, with global lexicographic tie-breaking and canonical codewords.

Added nine regression tests in `test_solver.py`. The new suite fails on the base implementation.

**Verification**
- All 11 tests pass with `make test`.
- All 1,599 multi-symbol size and length-limit combinations passed additional feasibility, completeness, prefix-freedom and cost checks.
- `git diff --check` passes.

Existing tests, Makefile and project checklist remain unchanged. All changes are uncommitted.