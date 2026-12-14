Implemented `apply_patch` in `jsonpatch.py` with all six operations, strict JSON Pointer validation, atomic failure, deep-copy independence, and exact JSON equality.

Added 21 regression tests in `test_patch.py`, including shared references and 2,200-level nesting without changing the recursion limit.

**Verification:** All 24 tests pass with `make test`, and `git diff --check` passes.

Existing tests, the test runner, and project checks remain unchanged. All changes are uncommitted.