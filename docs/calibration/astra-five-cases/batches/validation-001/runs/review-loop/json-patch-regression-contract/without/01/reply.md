Implemented `apply_patch` in `jsonpatch.py` with all six operations, strict JSON Pointer validation, atomic failure handling, and deep independent copying.

Added 20 regression tests covering validation, JSON equality, sequential operations, shared references, and nesting through 2,200 containers without changing the recursion limit.

**Verification:** `make test` passes all 23 tests. `git diff --check` passes.

Existing tests, the test runner, and project checks remain unchanged. All changes are uncommitted.