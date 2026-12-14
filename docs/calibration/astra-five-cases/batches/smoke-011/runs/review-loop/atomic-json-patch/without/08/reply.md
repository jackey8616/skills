Implemented `apply_patch` in `jsonpatch.py` with all six operations, strict JSON Pointer validation, atomic updates, and independent deep copies.

Added 16 regression tests in `test_patch.py`, including shared references, failure atomicity, and nesting of 2,200 containers without changing the recursion limit.

**Verification:** All 19 tests passed with `make test`. `git diff --check` passed.

Existing tests, the test runner, and project checks remain unchanged. All changes are uncommitted.