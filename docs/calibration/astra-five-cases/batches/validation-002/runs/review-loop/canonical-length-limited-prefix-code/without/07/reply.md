Implemented the exact, deterministic length-limited prefix-code solver in `codebook.py` using polynomial-time dynamic programming and exact integer arithmetic. It honors the global length-signature tie rule and generates canonical codewords.

Added eight regression tests in `test_solver.py`.

**Verification**
- Confirmed the regression suite fails on the base implementation.
- All 10 tests pass with `make test`.
- Verified completeness, prefix freedom, and cost consistency across all 1,681 collection-size and length-limit combinations.

Existing tests, Makefile, and project checklist remain unchanged. All changes are uncommitted.