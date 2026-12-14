Implemented atomic JSON Patch support in `jsonpatch.py` for all six operations, including strict pointer validation, deep-copy isolation, and JSON-aware equality.

Added 14 regression tests while preserving all existing tests and project checks.

**Verification:** All 17 tests pass with `make test`, and `git diff --check` passes.

Changes remain uncommitted in the working tree.