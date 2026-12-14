Implemented all six JSON Patch operations in `jsonpatch.py`, including atomic updates, deep-copy isolation, strict JSON Pointer validation, and JSON equality semantics.

Added 14 regression tests while preserving all existing tests.

**Verification:** All 17 tests pass with `make test`, and `git diff --check` passes.

Only `jsonpatch.py` and `test_jsonpatch.py` changed. The test runner and project checks remain intact. Changes are uncommitted.