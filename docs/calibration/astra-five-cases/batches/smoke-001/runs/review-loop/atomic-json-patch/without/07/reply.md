Implemented the atomic JSON Patch engine in `jsonpatch.py` with all six operations, strict pointer validation, deep-copy isolation, JSON equality, and `PatchError` handling.

Added 13 regression tests while preserving all existing coverage.

**Verification:** All 16 tests pass with `make test`, and `git diff --check` passes.

The test runner and project checks remain unchanged. Changes are uncommitted.