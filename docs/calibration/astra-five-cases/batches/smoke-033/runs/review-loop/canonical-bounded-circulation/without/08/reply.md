Implemented `minimum_flow` in `flow.py` with lower bounds, negative costs, beneficial circulations, exact integer arithmetic, and deterministic lexicographic tie-breaking.

Added 10 regression tests in `test_bounded_flow.py`. The new suite fails on the base implementation.

**Verification**
- All 13 tests pass with `make test`.
- 5,000 randomized small graphs matched exhaustive solutions.
- `git diff --check` passes.

Existing tests, Makefile, and project checks remain unchanged. All changes are uncommitted.