Implemented the deterministic minimum-cost flow solver in `flow.py`, including lower bounds, negative costs, beneficial circulations, exact integer arithmetic, and lexicographic tie-breaking.

Added 11 regression tests in `test_bounded_flow.py` covering the requested behavior and validation requirements.

**Verification**
- All 14 tests pass with `make test`.
- The new suite fails against the original implementation.
- Results matched exhaustive search on 5,000 random small graphs.
- `git diff --check` passes.

Existing tests, Makefile, and project checks remain unchanged. All changes are uncommitted.