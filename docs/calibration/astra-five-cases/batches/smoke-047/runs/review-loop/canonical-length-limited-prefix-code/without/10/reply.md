Implemented the exact, deterministic solver in `codebook.py` using polynomial-time dynamic programming and integer arithmetic. It handles global length-signature ties, canonical codewords, zero weights, and all specified bounds.

Added eight regression tests in `test_solver.py`, including exhaustive small-case comparisons.

**Verification**
- Confirmed the new tests fail on the base implementation.
- All 10 tests pass with `make test`.
- `git diff --check` passes.

Existing tests, Makefile, and project checklist remain unchanged. All changes are uncommitted.