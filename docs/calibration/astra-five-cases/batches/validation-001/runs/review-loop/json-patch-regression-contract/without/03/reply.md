Implemented the atomic JSON Patch engine in `jsonpatch.py` with all six operations, strict pointer validation, exact JSON equality, and independent deep copies.

Added 24 regression tests in `test_patch_engine.py`, including shared references, atomic failure, sequential edits, and 2,200-container nesting without changing the recursion limit.

**Verification:** All 27 tests pass with `make test`. `git diff --check` passes.

Existing tests, the test runner, and project checks remain unchanged. All changes are uncommitted.