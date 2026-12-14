Implemented the deterministic minimum-cost flow solver in `flow.py`, including lower bounds, negative-cost circulations, exact integer arithmetic, lexicographic tie-breaking, and input validation.

Added 12 regression tests in `test_bounded_flow.py`.

**Verification**
- All 15 tests pass with `make test`.
- The regression suite fails against the base implementation.
- All 5,000 randomized comparisons against exhaustive search passed.
- `git diff --check` passed.

Existing tests, Makefile, and project checks remain unchanged. All changes are uncommitted.