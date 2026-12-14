Implemented `minimum_flow` in `flow.py` with lower and upper bounds, negative costs, beneficial circulations, exact integer arithmetic, and deterministic lexicographic tie-breaking.

Added 11 regression tests in `test_bounded_flow.py` covering the requested behavior, validation, input preservation, and independent results.

**Verification**
- All 14 tests pass with `make test`.
- The new suite failed against the base implementation.
- All 3,000 randomized comparisons against exhaustive search passed.
- `git diff --check` passed.

Existing tests, Makefile, and project checks remain unchanged. All changes are uncommitted.