Implemented `minimum_flow` in `flow.py` with lower bounds, negative costs, beneficial circulations, exact integer arithmetic, and deterministic lexicographic tie-breaking.

Added 10 regression tests in `test_bounded_flow.py`, covering the requested behavior, validation, and input preservation.

**Verification**
- All 13 tests pass with `make test`.
- The new suite fails against the original implementation.
- All 5,000 randomized comparisons against exhaustive solutions passed.
- `git diff --check` passes.

Existing tests, Makefile, and project checks remain unchanged. Changes are uncommitted.