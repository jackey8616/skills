Implemented the atomic JSON Patch engine in `jsonpatch.py`, supporting all six operations, strict pointer validation, deep JSON equality, and independent handling of shared containers.

Added 22 regression tests in `test_patch_engine.py`, including atomic failure, sequential source reads, and 2,200-level nesting without changing the recursion limit.

**Verification:** All 25 tests pass with `make test`. `git diff --check` also passes.

Existing tests, the test runner, and project checks remain unchanged. All changes are uncommitted.