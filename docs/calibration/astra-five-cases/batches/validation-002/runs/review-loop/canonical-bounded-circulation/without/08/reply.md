Implemented the deterministic minimum-cost flow solver in `flow.py`, including lower bounds, negative-cost circulations, exact integer costs, lexicographic tie-breaking, and input validation.

Added 12 regression tests in `test_bounded_flow.py`.

**Verification**
- All 15 tests pass with `make test`.
- The new tests fail against the original implementation.
- All 5,000 randomized comparisons against exhaustive solutions passed.
- `git diff --check` passed.

Existing tests, Makefile, and project checks remain unchanged. All changes are uncommitted.