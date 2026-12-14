Implemented the exact, deterministic solver in `codebook.py` using polynomial-time dynamic programming, with global length-signature tie-breaking and canonical codewords.

Added regression tests in `test_solver.py` covering all requested behaviors.

**Verification**
- Confirmed the new tests fail on the base implementation.
- All 9 tests pass with `make test`.
- All 78 additional randomized checks pass.
- `git diff --check` passes.

Existing tests, Makefile, and project check list remain unchanged. All changes are uncommitted.