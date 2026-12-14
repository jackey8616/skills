Implemented `minimum_flow` in `flow.py` with exact integer optimization, lower bounds, negative-cost circulations, deterministic lexicographic tie-breaking, and input validation.

Added 13 regression tests in `test_bounded_flow.py`.

**Verification**
- All 16 tests pass with `make test`.
- The new suite fails against the original implementation.
- The solver matched exhaustive search on 5,000 randomized small graphs.
- `git diff --check` passes.

Existing tests, Makefile, and project checks remain unchanged. All changes are uncommitted.