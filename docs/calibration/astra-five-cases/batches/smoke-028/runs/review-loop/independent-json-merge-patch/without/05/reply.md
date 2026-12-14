Implemented the JSON merge-patch engine in `mergepatch.py` with recursive merge semantics, null deletion, array replacement, and fully independent output containers.

Added nine regression tests covering the requested behaviors, including shared references, exact boolean types, and nesting 2,200 levels deep without changing the recursion limit.

**Verification:** All nine new tests failed against the base implementation. All 12 tests now pass with `make test`, and `git diff --check` passes.

Existing tests, the test runner, and project checks remain unchanged. Changes are uncommitted.