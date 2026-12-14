Implemented the atomic JSON Patch engine in `jsonpatch.py` with all six operations, strict pointer validation, deep JSON equality, and independent container copies.

Added regression tests in `test_patch.py` covering validation, sequential operations, atomic failure, shared references, and nesting through 2,200 containers.

**Verification:** All 29 tests pass with `make test`. `git diff --check` also passes.

Existing tests, the test runner, and project checks remain unchanged. All changes are uncommitted.