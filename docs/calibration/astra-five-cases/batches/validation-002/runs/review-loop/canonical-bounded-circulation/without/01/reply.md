Implemented the deterministic integer minimum-cost flow solver in `flow.py`, including lower bounds, negative costs, beneficial circulations, exact lexicographic tie-breaking, and input validation.

Added 11 regression tests in `test_bounded_flow.py`.

**Verification**
- All 14 tests pass with `make test`.
- Confirmed the new suite fails against the original implementation.
- Matched exhaustive search on 5,000 small random graphs.
- `git diff --check` passes.

Existing tests, Makefile, and project checks remain unchanged. All changes are uncommitted.