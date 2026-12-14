Implemented the exact length-limited prefix-code solver in `codebook.py` using polynomial-time package-merge with integer-only arithmetic and global lexicographic tie-breaking.

Added nine regression tests in `test_solver.py`, covering optimality, canonical codes, length limits, validation, input preservation, and fresh results.

**Verification**
- Confirmed the regression suite fails against the base implementation.
- All 11 tests pass with `make test`.
- Passed 120 additional comparisons against an independent dynamic-programming solver.

Existing tests, Makefile, and project checklist remain unchanged. All changes are uncommitted.