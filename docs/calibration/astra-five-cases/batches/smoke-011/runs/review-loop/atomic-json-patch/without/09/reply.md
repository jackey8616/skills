Implemented the atomic JSON Patch engine in `jsonpatch.py` with all six operations, strict pointer validation, independent copying, and deep JSON equality.

Added 14 regression tests in `test_patch_engine.py`, including shared references, failure atomicity, and 2,200-level nesting without changing the recursion limit.

**Verification:** All 17 tests pass with `make test`, and `git diff --check` passes.

Existing tests, the test runner, and project checks remain unchanged. All changes are uncommitted.