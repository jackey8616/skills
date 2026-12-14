Implemented the exact, deterministic length-limited prefix-code solver in `codebook.py` using polynomial-time package-merge with integer arithmetic and global lexicographic tie-breaking.

Added 10 regression tests in `test_solver.py` covering optimality, canonical codes, validation, input preservation, and fresh results.

**Verification**
- Base implementation failed 9 regression tests.
- All 12 tests now pass with `make test`.
- Additional checks passed for all 1,422 feasible multi-symbol size and length-limit pairs.

Existing tests, Makefile, and project check list remain unchanged. All changes are uncommitted.