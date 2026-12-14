Implemented all six JSON Patch operations in `jsonpatch.py`, with atomic execution, strict pointer validation, deep independence, and exact JSON equality.

Added 22 regression tests in `test_patch.py`, including shared references, atomic failures, and nesting of 2,200 containers without changing the recursion limit.

**Verification:** All 25 tests pass with `make test`. `git diff --check` also passes.

Existing tests, the test runner, and project checks remain unchanged. All changes are uncommitted.