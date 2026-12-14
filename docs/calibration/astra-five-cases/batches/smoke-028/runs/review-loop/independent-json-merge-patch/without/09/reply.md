Implemented the JSON merge-patch engine in `mergepatch.py` using an iterative stack. It supports recursive merges, null deletion, array replacement, independent container copies, and deep nesting without changing the recursion limit.

Added 12 regression tests covering the requested behaviors, including shared references, exact boolean types, and 2,200-level nesting.

**Verification:** All 15 tests pass with `make test`. The new tests fail against the original implementation. `git diff --check` passes.

Existing tests and project checks remain unchanged. All changes are uncommitted.