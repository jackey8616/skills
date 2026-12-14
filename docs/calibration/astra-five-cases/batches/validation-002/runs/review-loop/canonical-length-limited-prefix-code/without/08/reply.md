Implemented the exact, deterministic length-limited prefix-code solver in `codebook.py` using polynomial dynamic programming, integer arithmetic, global lexicographic tie-breaking, and canonical codewords.

Added eight regression tests in `test_solver.py`, including exhaustive small-case comparisons and full-bound coverage.

**Verification**
- The regression suite failed against the base implementation.
- All 10 tests pass with `make test`.
- `git diff --check` passes.

Existing tests, Makefile, and project checklist remain unchanged. All changes are uncommitted.