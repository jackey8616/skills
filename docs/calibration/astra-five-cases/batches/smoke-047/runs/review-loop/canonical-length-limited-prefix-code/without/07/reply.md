Implemented the exact, deterministic solver in `codebook.py` using polynomial-time dynamic programming, with global length-signature tie-breaking and canonical codewords.

Added regression tests in `test_solver.py` covering the requested behavior.

**Verification**
- Confirmed the new regression suite fails on the base implementation.
- All 8 tests pass with `make test`.
- All 1,681 symbol-count and length-limit combinations passed additional consistency checks.
- `git diff --check` passes.

Existing tests, Makefile, and project checklist remain unchanged. All changes are uncommitted.