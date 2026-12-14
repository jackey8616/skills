Implemented `minimum_flow` in `flow.py` with lower bounds, negative costs, beneficial circulations, exact integer arithmetic, deterministic lexicographic tie-breaking, and input validation.

Added 12 regression tests in `test_bounded_flow.py`, covering the requested behavior and full collection limits.

**Verification**
- All 15 tests pass with `make test`.
- The new suite fails on the original implementation.
- All 3,000 randomized comparisons against exhaustive search passed.
- `git diff --check` passed.

Existing tests, Makefile, and project checks remain unchanged. All changes are uncommitted.