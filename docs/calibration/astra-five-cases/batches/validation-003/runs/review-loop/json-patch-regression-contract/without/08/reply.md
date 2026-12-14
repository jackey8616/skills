Implemented all six JSON Patch operations in `jsonpatch.py`, with atomic execution, strict pointer validation, deep JSON equality, and independent handling of shared containers.

Added 21 regression tests covering validation, sequential operations, atomic failure, input independence, subclasses, and nesting through 2,200 containers without changing the recursion limit.

**Verification:** All 24 tests passed with `make test`. `git diff --check` passed.

Existing tests, the test runner, and project checks remain unchanged. All changes are uncommitted.