Implemented the deterministic minimum-cost flow solver in `flow.py` using successive shortest paths and exact integer arithmetic. It supports lower bounds, negative costs, beneficial circulations, self-loops, parallel edges, and lexicographic tie-breaking.

Added 10 regression tests in `test_bounded_flow.py`.

**Verification**
- Confirmed the new tests fail on the base implementation.
- All 13 tests pass with `make test`.
- All 2,000 randomized comparisons against exhaustive search passed.
- `git diff --check` passed.

Existing tests, Makefile, and project checks remain unchanged. All changes are uncommitted.