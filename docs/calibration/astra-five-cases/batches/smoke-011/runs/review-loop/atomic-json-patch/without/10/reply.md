Implemented all six JSON Patch operations in `jsonpatch.py`, including atomic updates, strict pointer validation, independent copying, and deep JSON equality.

Added 16 regression tests in `test_patch.py`, including shared references and nesting of 2,200 containers.

**Verification:** All 19 tests pass with `make test`, and `git diff --check` passes.

Existing tests, the test runner, and project checks remain unchanged. All changes are uncommitted.