Implemented the deterministic minimum-cost flow solver in `flow.py`, including lower bounds, negative-cost circulations, exact integer costs, lexicographic tie-breaking, and input validation.

Added 12 regression tests in `test_bounded_flow.py`. They fail against the base implementation and pass with the new solver.

Verification completed:
- All 15 tests pass with `make test`.
- 5,000 randomized small graphs matched exhaustive reference solutions.
- `git diff --check` passes.

Existing tests, Makefile, and project checks remain unchanged. All changes are uncommitted.