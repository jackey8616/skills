Implemented the atomic JSON Patch engine in `jsonpatch.py` with all six operations, strict pointer validation, deep JSON equality, and independent copies of shared containers.

Added 20 regression tests covering validation, sequential operations, atomic failure, input independence, subclasses, and nesting beyond 2,000 containers.

**Verification:** All 23 tests pass with `make test`, and `git diff --check` passes.

Existing tests, the test runner, and project checks remain unchanged. All changes are uncommitted.