Implemented JSON merge-patch semantics in `mergepatch.py`, including recursive object merging, null deletion, array replacement, and fully independent output containers.

Added nine regression tests covering the requested behaviors, including shared references, exact boolean types, subclasses, and 2,200 levels of nesting without changing the recursion limit.

**Verification:** All 12 tests pass with `make test`. The new tests failed against the original implementation, and `git diff --check` passes.

The test runner and project checks remain unchanged. All changes are uncommitted.