Implemented all six JSON Patch operations in `jsonpatch.py`, with atomic updates, strict pointer validation, deep JSON equality, and independent handling of shared containers.

Added 21 regression tests in `test_patch.py`, including nesting of 2,200 containers without changing the recursion limit.

**Verification:** All 24 tests pass with `make test`, and `git diff --check` passes.

Existing tests, the test runner, and project checks remain unchanged. All changes are uncommitted.