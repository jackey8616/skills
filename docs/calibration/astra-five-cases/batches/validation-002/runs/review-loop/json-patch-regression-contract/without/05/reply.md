Implemented the atomic JSON Patch engine in `jsonpatch.py`, supporting all six operations, strict pointer validation, exact JSON equality, and independent deep copies.

Added 22 regression tests in `test_patch.py`, including atomic failure, shared references, sequential operations, and nesting of 2,200 containers without changing the recursion limit.

**Verification:** All 25 tests pass with `make test`. `git diff --check` also passes.

Existing tests, the test runner, and project checks remain unchanged. All changes are uncommitted.