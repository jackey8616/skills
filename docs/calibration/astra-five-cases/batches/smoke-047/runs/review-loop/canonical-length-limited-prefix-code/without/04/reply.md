Implemented the exact length-limited prefix-code solver in `codebook.py` using polynomial dynamic programming, with global lexicographic tie-breaking and canonical codewords.

Added eight regression tests in `test_solver.py`.

**Verification**
- Confirmed the new regressions fail on the base implementation.
- All 10 tests pass with `make test`.
- All 1,599 additional size and length-limit combinations passed.
- `git diff --check` passed.

Existing tests, Makefile and project checklist remain unchanged. All changes are uncommitted.