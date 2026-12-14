Implemented all six JSON Patch operations in `jsonpatch.py`, including atomic updates, strict pointer validation, deep-copy isolation, JSON equality, and consistent `PatchError` handling.

Added 13 regression tests while preserving all existing tests and project checks.

**Verification:** All 16 tests pass with `make test`. `git diff --check` also passes.

Changes remain uncommitted in the working tree.