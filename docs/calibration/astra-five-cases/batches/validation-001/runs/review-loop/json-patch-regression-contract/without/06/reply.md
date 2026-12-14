Implemented all six JSON Patch operations in `jsonpatch.py`, including strict pointer validation, atomic failure handling, independent container copies, and deep JSON equality.

Added 22 regression tests in `test_patch.py`, including coverage for shared references and nesting 2,200 containers deep without changing the recursion limit.

**Verification:** All 25 tests pass with `make test`, and `git diff --check` passes.

Existing tests, the test runner, and project checks remain unchanged. All changes are uncommitted.