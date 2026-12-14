Implemented `minimum_flow` in `flow.py` with lower bounds, negative costs, beneficial circulations, strict validation, and exact lexicographic tie-breaking using integer arithmetic.

Added 11 regression tests in `test_bounded_flow.py`.

Verification:
- All 14 tests pass with `make test`.
- The new suite fails against the base implementation.
- All 5,000 randomized comparisons against exhaustive search passed.
- `git diff --check` passed.

Existing tests, Makefile, and project checks remain unchanged. Changes are uncommitted.