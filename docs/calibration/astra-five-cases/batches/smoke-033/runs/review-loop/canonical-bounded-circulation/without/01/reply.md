Implemented the deterministic minimum-cost flow solver in `flow.py`, including lower bounds, negative costs and circulations, exact integer arithmetic, lexicographic tie-breaking, and input validation.

Added 11 regression tests in `test_bounded_flow.py`.

**Verification**
- All 14 tests pass with `make test`.
- Confirmed the regression suite fails against the base implementation.
- Matched exhaustive search on 3,000 randomized small graphs.
- `git diff --check` passes.

Existing tests, Makefile, and project checks remain unchanged. All changes are uncommitted.