Implemented the deterministic minimum-cost flow solver in `flow.py` using successive shortest augmenting paths and exact integer arithmetic. It supports lower bounds, negative costs, beneficial circulations, self-loops, parallel edges, and global lexicographic tie-breaking.

Added 11 regression tests in `test_bounded_flow.py`.

**Verification**
- All 14 tests pass with `make test`.
- The regression suite fails against the base implementation.
- All 3,000 randomized cases matched an exhaustive reference solver.
- `git diff --check` passes.

Existing tests, the Makefile, and project checks remain unchanged. All changes are uncommitted.