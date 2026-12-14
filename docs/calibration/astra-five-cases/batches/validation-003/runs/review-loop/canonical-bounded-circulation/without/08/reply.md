Implemented the deterministic minimum-cost flow solver in `flow.py` using exact integer arithmetic and shortest-path augmentation. It supports lower bounds, negative costs, beneficial circulations, self-loops, parallel edges, and global lexicographic tie-breaking.

Added regression tests in `test_bounded_flow.py` covering validation, infeasibility, input preservation, independent results, and full-size graphs.

**Verification**
- Confirmed the new suite fails on the base implementation.
- All 12 tests pass with `make test`.
- All 5,000 randomized comparisons against exhaustive solutions passed.

Existing tests, Makefile, and project checks remain unchanged. All changes are uncommitted.