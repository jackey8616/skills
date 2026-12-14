Implemented `minimum_flow` in `flow.py` with exact integer costs, lower and upper bounds, negative-cost circulations, deterministic lexicographic tie-breaking, and full input validation.

Added 11 regression tests in `test_bounded_flow.py`.

**Verification**
- All 14 tests pass with `make test`.
- Confirmed the new suite fails against the original implementation.
- Passed 3,000 randomized comparisons against exhaustive solutions.
- `git diff --check` passes.

Existing tests, Makefile, and project checks remain unchanged. All changes are uncommitted.