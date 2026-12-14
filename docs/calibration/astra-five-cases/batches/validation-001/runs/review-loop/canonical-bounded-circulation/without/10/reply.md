Implemented the deterministic minimum-cost flow solver in `flow.py` and added 11 regression tests in `test_bounded_flow.py`.

The solver supports lower bounds, negative costs and circulations, self-loops, parallel edges, exact integer arithmetic, and global lexicographic tie-breaking.

**Verification**
- All 14 tests pass with `make test`.
- The new regression suite failed against the base implementation as expected.
- All 5,000 randomized comparisons against exhaustive search passed.
- `git diff --check` passed.

Existing tests, Makefile, and project checks remain unchanged. Changes are uncommitted.