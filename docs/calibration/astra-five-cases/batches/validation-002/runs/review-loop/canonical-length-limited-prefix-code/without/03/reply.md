Implemented the exact length-limited prefix-code solver in `codebook.py` using polynomial-time dynamic programming, exact integer arithmetic, global lexicographic tie-breaking, and canonical codeword generation.

Added eight regression tests in `test_solver.py`, including exhaustive small-instance comparisons and full-bound cases.

**Verification:** All 10 tests pass with `make test`. Confirmed the new regression suite fails on the base implementation. `git diff --check` passes.

Existing tests, Makefile, and project checklist remain unchanged. All changes are uncommitted.