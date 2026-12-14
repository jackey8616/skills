Implemented `minimum_flow` in `flow.py` with lower bounds, negative costs, beneficial circulations, exact integer arithmetic, and deterministic lexicographic tie-breaking.

Added 11 regression tests in `test_bounded_flow.py`, covering validation, infeasibility, input preservation, independent results, and the full graph-size limits.

**Verification**
- All 14 tests pass with `make test`.
- Confirmed the new suite fails on the base implementation.
- Passed 3,000 randomized comparisons against exhaustive search.

Existing tests, Makefile, and project checks remain unchanged. All changes are uncommitted.