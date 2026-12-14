Implemented the atomic JSON Patch engine in `jsonpatch.py`, supporting all six operations, strict pointer validation, JSON equality, independent copies, and deeply nested values without changing the recursion limit.

Added 22 regression tests in `test_patch.py`, preserving all existing tests and project checks.

**Verification:** All 25 tests passed with `make test`, including the 2,100-container nesting case. `git diff --check` passed.

Changes remain uncommitted.