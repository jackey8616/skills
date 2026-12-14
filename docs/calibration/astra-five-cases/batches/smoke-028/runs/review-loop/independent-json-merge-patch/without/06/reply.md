Implemented JSON merge patch in `mergepatch.py` using an iterative stack. It handles nested merges, null deletion, array replacement, and independent copies of every container occurrence without changing the recursion limit.

Added nine regression tests covering the requested semantics, including nesting to 2,200 levels.

**Verification:** The new tests failed against the base implementation. All 12 tests now pass with `make test`, and `git diff --check` passes.

Existing tests, the test runner, and project checks remain unchanged. All changes are uncommitted.