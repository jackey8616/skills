Implemented the atomic JSON Patch engine in `jsonpatch.py`, supporting all six operations, strict pointer validation, JSON equality, independent container copies, and nesting beyond 2,000 levels without changing the recursion limit.

Added 21 regression tests in `test_patch.py`, preserving all existing tests and project checks.

**Verification:** `make test` passed all 24 tests. `git diff --check` passed.

Changes remain uncommitted in the working tree.