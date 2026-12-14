Implemented the deterministic minimum-cost flow solver in `flow.py` using exact integer arithmetic and successive shortest paths. It supports lower bounds, negative costs, beneficial circulations, self-loops, parallel edges, and lexicographic flow-vector tie-breaking.

Added 13 regression tests in `test_bounded_flow.py` covering the requested behavior and validation rules.

**Verification**
- All 16 tests pass with `make test`.
- The regression suite fails on the base implementation.
- All 5,000 randomized comparisons against exhaustive search matched.
- `git diff --check` passes.

Existing tests, Makefile, and project checks remain unchanged. Changes are uncommitted.