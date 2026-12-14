Implemented `apply_patch` in `jsonpatch.py` with all six operations, atomic execution, strict JSON Pointer validation, and deep JSON equality.

The engine handles shared references independently and supports nesting beyond 2,000 containers without changing Python’s recursion limit.

Added 23 regression tests while preserving all existing tests.

**Verification:** All 26 tests pass with `make test`, and `git diff --check` passes. The test runner and project checks remain unchanged. Changes are uncommitted.