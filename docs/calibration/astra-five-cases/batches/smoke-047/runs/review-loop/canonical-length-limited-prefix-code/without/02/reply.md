Implemented the exact, deterministic length-limited prefix-code solver in `codebook.py`, including global lexicographic tie-breaking, canonical codewords, and arbitrary-precision integer costs.

Added eight regression tests in `test_solver.py`.

**Verification**
- All 10 tests pass with `make test`.
- Seven new tests failed against the base implementation.
- All 1,599 additional size and length-limit checks passed.
- `git diff --check` passed.

Existing tests, the Makefile, and the project checklist remain unchanged. All changes are uncommitted.