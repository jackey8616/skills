Implemented all six JSON Patch operations in `jsonpatch.py`, including atomic updates, strict JSON Pointer validation, deep-copy isolation, and JSON-aware equality.

Added 15 regression tests while preserving the three existing tests. **All 18 tests pass** with `make test`. The original implementation fails 12 of the new tests.

`git diff --check` passes. The test runner and project checks remain unchanged, and all changes are uncommitted.