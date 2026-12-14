Implemented the atomic JSON Patch engine in `jsonpatch.py` with all six operations, strict pointer validation, deep JSON equality, and independent container copies.

Added 18 regression tests in `test_engine.py`, covering validation, sequential operations, atomic failure, shared references, and nesting of 2,200 containers without changing the recursion limit.

**Verification:** All 21 tests pass with `make test`. `git diff --check` passes.

Existing tests, the test runner, and project checks remain unchanged. All changes are uncommitted.