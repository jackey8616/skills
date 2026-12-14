Implemented the deterministic minimum-cost flow solver in `flow.py`, including lower bounds, negative costs, beneficial circulations, exact integer arithmetic, and lexicographic tie-breaking.

Added regression tests in `test_bounded_flow.py` covering the requested behavior and validation rules.

**Verification**
- Confirmed the new tests fail against the base implementation.
- All 14 tests pass with `make test`.
- All 3,000 randomized comparisons against exhaustive search matched.
- `git diff --check` passes.

Existing tests, Makefile, and project checks remain unchanged. All changes are uncommitted.