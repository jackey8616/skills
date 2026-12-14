Implemented the deterministic minimum-cost flow solver in `flow.py`, including lower bounds, negative costs and circulations, exact integer arithmetic, lexicographic tie-breaking, and input validation.

Added 12 regression tests in `test_bounded_flow.py`.

**Verification**
- All 15 tests pass with `make test`.
- All 3,000 randomized comparisons against exhaustive search matched.
- The regression suite failed against the original implementation.
- `git diff --check` passes.

Existing tests, Makefile, and project checks remain unchanged. Changes are uncommitted.