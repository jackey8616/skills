Implemented the exact, deterministic solver in `codebook.py` using polynomial-time binary package-merge, with integer-only optimization and global lexicographic tie-breaking.

Added regression tests in `test_solver.py` covering all requested behaviors, including 567 exhaustive small-case comparisons and full-bound inputs.

**Verification**
- Confirmed the new tests fail on the base implementation.
- All 8 collected tests pass with `make test`.
- `git diff --check` passes.

Existing tests, Makefile, and project check list remain unchanged. All changes are uncommitted.