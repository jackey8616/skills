Implemented the atomic JSON Patch engine in `jsonpatch.py` with all six operations, strict pointer validation, deep JSON equality, and independent copying of shared containers.

Added 21 regression tests covering validation, sequential edits, atomic failures, subclasses, and nesting through 2,200 containers without changing the recursion limit.

**Verification:** All 24 tests pass with `make test`. `git diff --check` also passes.

Existing tests, the test runner, and project checks remain unchanged. All changes are uncommitted.