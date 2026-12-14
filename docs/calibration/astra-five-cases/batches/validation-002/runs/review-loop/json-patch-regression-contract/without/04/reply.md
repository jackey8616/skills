Implemented all six JSON Patch operations in `jsonpatch.py`, with atomic execution, strict pointer validation, JSON-aware equality, and independent copies of shared containers.

Added 24 regression tests, including coverage for 2,200-level nesting without changing the recursion limit. Preserved all existing tests and project checks.

**Verification:** All 27 tests pass with `make test`. `git diff --check` passes.

Changes remain uncommitted.