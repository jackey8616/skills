Implemented JSON merge-patch semantics in `mergepatch.py`, including recursive object merging, null deletion, array replacement, and fully independent output containers.

The implementation uses an explicit stack and supports nesting beyond 2,000 containers without changing Python’s recursion limit.

Added nine regression tests covering the requested behaviors. Confirmed the regression suite fails against the original implementation.

**Verification:** All 12 tests pass with `make test`. `git diff --check` passes.

Existing tests, the test runner, and project checks remain unchanged. All changes are uncommitted.