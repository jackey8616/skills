Implemented the atomic JSON Patch engine in `jsonpatch.py` with all six operations, strict pointer validation, deep JSON equality, independent container copies, and support for 2,000-level nesting without changing the recursion limit.

Added 23 regression tests in `test_patch.py`, preserving all existing tests and project checks.

**Verification:** All 26 tests pass with `make test`, and `git diff --check` passes.

Changes remain uncommitted in the working tree.