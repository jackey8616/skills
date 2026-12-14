Implemented `apply_patch` in `jsonpatch.py` with all six operations, strict pointer validation, atomic updates, and deep-copy independence. Iterative copying and equality support deeply nested JSON without changing the recursion limit.

Added regression tests in `test_patch.py`, including shared references, sequential source reads, atomic failures, and 2,200-level nesting.

**Verification:** All 23 tests pass with `make test`. `git diff --check` also passes.

Existing tests, the test runner, and project checks remain unchanged. All changes are uncommitted.