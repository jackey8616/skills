Implemented the atomic JSON Patch engine in `jsonpatch.py`, supporting all six operations, strict pointer validation, deep JSON equality, and independent copies of shared containers.

Added 24 regression tests in `test_patch_engine.py`, including atomic failure and nesting up to 4,400 containers without changing the recursion limit.

**Verification:** All 27 tests pass with `make test`. `git diff --check` passes.

Existing tests, the test runner, and project checks remain unchanged. Changes are uncommitted.