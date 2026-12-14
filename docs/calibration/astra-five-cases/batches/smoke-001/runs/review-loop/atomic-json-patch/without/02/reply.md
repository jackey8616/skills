Implemented the atomic JSON Patch engine in `jsonpatch.py` with all six operations, strict JSON Pointer validation, deep-copy isolation, and JSON-aware equality.

Added 15 regression tests while preserving all three existing tests.

**Verification:** All 18 tests pass with `make test`, and `git diff --check` passes.

Only `jsonpatch.py` and `test_jsonpatch.py` changed. The test runner and project checks remain intact, and all changes are uncommitted.