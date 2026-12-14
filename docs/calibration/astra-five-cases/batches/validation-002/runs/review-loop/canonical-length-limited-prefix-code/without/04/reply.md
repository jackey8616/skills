Implemented the exact, deterministic prefix-code solver in `codebook.py` using polynomial-time dynamic programming, exact integer arithmetic, global lexicographic tie-breaking, and canonical codeword generation.

Added regression tests in `test_solver.py` covering the requested behavior, including exhaustive optimality checks on small inputs and the full 40-symbol bound.

**Verification**
- Base implementation failed the new regression suite.
- All 9 tests pass with `make test`.
- `git diff --check` passes.

Existing tests, Makefile, and project checklist remain unchanged. All changes are uncommitted.