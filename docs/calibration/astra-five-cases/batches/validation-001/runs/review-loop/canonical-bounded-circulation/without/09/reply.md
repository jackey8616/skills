Implemented the deterministic minimum-cost flow solver in `flow.py` with lower bounds, negative costs, beneficial circulations, exact integer arithmetic, and lexicographic tie-breaking.

Added 13 regression tests in `test_bounded_flow.py`.

**Verification**
- All 16 tests pass with `make test`.
- Confirmed the new suite fails against the base implementation.
- Matched exhaustive search on 5,000 randomized small graphs.
- `git diff --check` passes.

Existing tests, Makefile, and project checks remain unchanged. All changes are uncommitted.