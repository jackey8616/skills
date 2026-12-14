Implemented `apply_patch` in `jsonpatch.py` with all six operations, strict JSON Pointer validation, atomic execution, independent deep copies, and JSON-aware equality.

Added 15 regression tests in `test_patch.py`, including shared references, failed-operation atomicity, and 2,200-level nesting without changing the recursion limit.

**Verification:** All 18 tests pass with `make test`, and `git diff --check` passes.

Existing tests, the test runner, and project checks remain unchanged. All changes are uncommitted.