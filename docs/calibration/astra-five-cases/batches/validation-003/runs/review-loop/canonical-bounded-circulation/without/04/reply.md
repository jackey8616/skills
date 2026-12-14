Implemented the deterministic integer minimum-cost flow solver in `flow.py`, including lower bounds, negative-cost circulations, exact integer costs, and lexicographic tie-breaking.

Added 11 regression tests covering the requested behavior and validation rules.

**Verification**
- All 14 tests pass with `make test`.
- The new suite fails against the original implementation.
- All 5,000 randomized small graphs matched exhaustive-search results.
- `git diff --check` passes.

Existing tests, Makefile, and project checks remain unchanged. All changes are uncommitted.