Implemented the atomic JSON Patch engine in `jsonpatch.py` with all six operations, strict JSON Pointer validation, independent copying, and deep JSON equality.

Added 15 regression tests covering malformed operations, atomicity, shared references, move semantics, and nesting through 2,200 containers without changing the recursion limit.

**Verification:** All 18 tests pass with `make test`, including the three existing tests. `git diff --check` passes.

The test runner and project checks remain unchanged. All changes are uncommitted.