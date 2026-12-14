Implemented the atomic JSON Patch engine in `jsonpatch.py`, supporting all six operations, strict pointer validation, deep-copy isolation, JSON equality, and `PatchError` handling.

Added 15 regression tests in `test_patch.py` while preserving all existing tests and project checks.

**Verification**
- `make test` passes all 18 tests.
- The new regression suite detects failures in the original implementation.
- `git diff --check` passes.

All changes remain uncommitted in the working tree.