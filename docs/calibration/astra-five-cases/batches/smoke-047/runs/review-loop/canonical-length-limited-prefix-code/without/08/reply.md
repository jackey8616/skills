Implemented the exact, deterministic solver in `codebook.py` using polynomial-time dynamic programming and arbitrary-precision integer arithmetic. It handles global lexicographic ties, canonical codewords, zero weights, and infeasible limits.

Added regression tests in `test_solver.py` covering the requested behavior.

- Confirmed the regression suite fails on the base implementation.
- All 9 tests pass with `make test`.
- Verified all 1,599 multi-symbol size and length-limit combinations.
- `git diff --check` passes.

Existing tests, Makefile, and project checklist remain unchanged. All changes are uncommitted.