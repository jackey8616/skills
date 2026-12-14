Implemented the exact length-limited solver in `codebook.py` using polynomial-time package-merge, with integer-only optimization, global lexicographic tie-breaking, and canonical codewords.

Added nine regression tests in `test_solver.py` covering optimality, feasibility, ties, validation, input preservation, and fresh results.

**Verification:** All 11 tests pass with `make test`. All nine new tests fail against the base implementation. `git diff --check` passes.

Existing tests, Makefile, and project checklist remain unchanged. All changes are uncommitted.