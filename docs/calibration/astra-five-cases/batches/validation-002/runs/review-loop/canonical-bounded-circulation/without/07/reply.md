Implemented the deterministic minimum-cost flow solver in `flow.py`, including lower bounds, negative costs, beneficial circulations, exact integer arithmetic, and lexicographic tie-breaking.

Added 12 regression tests in `test_bounded_flow.py`, covering validation, infeasibility, full-size inputs, input preservation, and independent results.

**Verification**
- All 15 tests pass with `make test`.
- The regression suite fails against the original implementation.
- All 3,000 randomized small graphs matched exhaustive search.
- `git diff --check` passes.

Existing tests, Makefile, and project checks remain unchanged. Changes are uncommitted.