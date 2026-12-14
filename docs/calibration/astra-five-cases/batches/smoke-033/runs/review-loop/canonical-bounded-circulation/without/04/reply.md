Implemented the deterministic minimum-cost flow solver in `flow.py`, including lower bounds, negative-cost circulations, exact integer arithmetic, lexicographic tie-breaking, and input validation.

Added 10 regression tests in `test_bounded_flow.py`.

**Verification**
- All 13 tests pass with `make test`.
- The regression suite fails against the original implementation.
- All 3,000 randomized comparisons against exhaustive solutions passed.
- `git diff --check` passes.

Existing tests, Makefile, and project checks remain unchanged. Changes are uncommitted.