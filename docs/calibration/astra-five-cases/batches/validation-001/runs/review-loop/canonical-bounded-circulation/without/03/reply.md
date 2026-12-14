Implemented `minimum_flow` in `flow.py` with exact integer optimization, lower and upper bounds, negative-cost circulations, deterministic lexicographic tie-breaking, and input validation.

Added 13 regression tests in `test_bounded_flow.py`, covering the requested behavior and full collection sizes.

**Verification**
- All 16 tests pass with `make test`.
- The new regression suite fails against the original implementation.
- All 4,000 randomized comparisons against exhaustive search passed.
- `git diff --check` passed.

Existing tests, Makefile, and project checks remain unchanged. All changes are uncommitted.