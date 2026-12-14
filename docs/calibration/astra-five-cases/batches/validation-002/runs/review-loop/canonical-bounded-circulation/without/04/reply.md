Implemented the deterministic integer minimum-cost flow solver in `flow.py`, including lower bounds, negative costs and circulations, exact lexicographic tie-breaking, and input validation.

Added 11 regression tests in `test_bounded_flow.py`.

**Verification**
- Confirmed the new tests fail on the original implementation.
- All 14 tests pass with `make test`.
- Matched exhaustive search on 5,000 randomized small graphs.
- `git diff --check` passes.

Existing tests, Makefile, and project checks remain unchanged. All changes are uncommitted.