Implemented all six JSON Patch operations in `jsonpatch.py`, including atomic updates, strict pointer validation, deep-copy independence, and JSON-aware equality.

Added 12 regression tests in `test_patch_engine.py`. All 15 tests pass with `make test`, and the new tests detect failures in the original implementation.

Existing tests, the test runner, and project checks remain unchanged. All changes are uncommitted.