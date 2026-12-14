Implemented `apply_patch` in `jsonpatch.py` with all six operations, atomic execution, strict JSON Pointer validation, and deep JSON equality.

Added 20 regression tests in `test_patch.py`, including shared-reference independence, atomic failures, sequential operations, and nesting beyond 2,000 containers.

**Verification:** All 23 tests pass with `make test`. `git diff --check` passes.

Existing tests, the test runner, and project checks remain unchanged. All changes are uncommitted.