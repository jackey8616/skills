Implemented the deterministic minimum-cost flow solver in `flow.py` with lower bounds, negative costs, exact integer arithmetic, lexicographic tie-breaking, and input validation.

Added 12 regression tests in `test_bounded_flow.py`.

**Verification**
- All 15 tests pass with `make test`.
- Confirmed the new suite fails against the original implementation.
- Matched exhaustive search on 5,000 randomized small graphs.
- Passed the full-size 30-node, 80-edge test.

Existing tests, Makefile, and project checks remain unchanged. All changes are uncommitted.