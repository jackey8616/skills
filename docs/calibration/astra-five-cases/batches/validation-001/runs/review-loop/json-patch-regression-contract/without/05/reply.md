Implemented the atomic JSON Patch engine in `jsonpatch.py`, supporting all six operations, strict pointer validation, deep JSON equality, independent copies, and nesting beyond 2,000 containers without changing the recursion limit.

Added 22 regression tests in `test_patch.py`, preserving all existing tests and project checks.

**Verification:** All 25 tests pass with `make test`, and `git diff --check` passes.

Changes remain uncommitted in the working tree.