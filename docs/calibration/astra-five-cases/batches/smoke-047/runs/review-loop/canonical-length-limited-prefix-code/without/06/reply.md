Implemented the exact, deterministic solver in `codebook.py` using polynomial-time package-merge with global lexicographic tie-breaking and canonical codewords.

Added eight regression tests in `test_solver.py`, including exhaustive small-case optimality checks and full-bound cases.

- Confirmed the new tests fail on the base implementation.
- All 10 tests pass with `make test`.
- `git diff --check` passes.

Existing tests, Makefile, and project check list remain unchanged. All changes are uncommitted.