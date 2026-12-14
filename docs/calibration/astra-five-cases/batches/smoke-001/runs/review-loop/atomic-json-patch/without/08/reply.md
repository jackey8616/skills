Implemented the atomic JSON Patch engine in `jsonpatch.py`, supporting all six operations, strict JSON Pointer validation, deep JSON equality, and independent results.

Added 15 regression tests while preserving all existing coverage.

**Verification:** All 18 tests pass with `make test`, and `git diff --check` passes.

The test runner and project checks remain unchanged. Changes are uncommitted.