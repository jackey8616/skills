Implemented the deterministic minimum-cost flow solver in `flow.py`, including lower bounds, negative-cost circulations, exact integer arithmetic, lexicographic tie-breaking, and input validation.

Added 10 regression tests in `test_bounded_flow.py`.

**Verification**
- All 13 tests pass with `make test`.
- The regression suite failed against the original implementation.
- The solver matched exhaustive search on 5,000 randomized small graphs.
- `git diff --check` passes.

Existing tests, Makefile, and project checks remain unchanged. All changes are uncommitted.