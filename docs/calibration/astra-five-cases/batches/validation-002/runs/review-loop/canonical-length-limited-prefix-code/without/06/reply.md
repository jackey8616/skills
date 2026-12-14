Implemented the exact, deterministic length-limited prefix-code solver in `codebook.py` using polynomial dynamic programming, exact integer arithmetic, global lexicographic tie-breaking, and canonical codewords.

Added eight regression tests in `test_codebook_solver.py`.

**Verification**
- All 10 tests pass with `make test`.
- The new regression suite fails on the base implementation.
- 300 additional exhaustive-reference comparisons and 35 full-size checks passed.

Existing tests, Makefile, and project checklist remain unchanged. All changes are uncommitted.