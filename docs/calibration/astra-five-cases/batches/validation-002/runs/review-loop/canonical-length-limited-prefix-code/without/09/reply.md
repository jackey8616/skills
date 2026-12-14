Implemented the exact, deterministic solver in `codebook.py` using polynomial-time dynamic programming. It respects length limits, global lexicographic tie-breaking, arbitrary-size integer weights, and canonical codeword generation.

Added regression tests in `test_solver.py`.

**Verification**
- Seven regression tests failed against the base implementation.
- All 10 tests now pass with `make test`.
- Additional checks passed for every collection size from 2 through 40.

Existing tests, Makefile, and project checklist remain unchanged. All changes are uncommitted.