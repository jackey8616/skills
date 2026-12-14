Implemented the deterministic minimum-cost flow solver in `flow.py` with lower bounds, negative costs, beneficial circulations, exact integer arithmetic, and global lexicographic tie-breaking.

Added 11 regression tests in `test_bounded_flow.py` covering the requested behavior, validation, input preservation, and full-size graphs.

**Verification**
- All 14 tests pass with `make test`.
- Confirmed the regression suite fails against the base implementation.
- Matched exhaustive search on 3,000 randomized small graphs.
- `git diff --check` passes.

Existing tests, Makefile, and project checks remain unchanged. All changes are uncommitted.