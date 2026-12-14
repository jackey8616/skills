Implemented all six JSON Patch operations in `jsonpatch.py`, including atomic failure handling, strict pointer validation, exact JSON equality, and independent copying of shared containers.

Added regression tests in `test_patch.py`, covering nesting beyond 2,000 containers without changing the recursion limit.

**Verification:** All 26 tests pass with `make test`. `git diff --check` also passes.

Existing tests, the test runner, and project checks remain unchanged. All changes are uncommitted.