Implemented `minimum_flow` in `flow.py` with exact integer optimization, lower and upper bounds, negative-cost circulations, deterministic lexicographic tie-breaking, and input validation.

Added 12 regression tests in `test_bounded_flow.py`.

**Verification**
- All 15 tests pass with `make test`.
- Confirmed the regression suite fails against the base implementation.
- Matched exhaustive search on 5,000 randomly generated small graphs.
- `git diff --check` passes.

Existing tests, Makefile, and project checks remain unchanged. All changes are uncommitted.