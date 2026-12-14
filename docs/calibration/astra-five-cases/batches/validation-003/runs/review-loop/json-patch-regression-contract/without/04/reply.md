Implemented `apply_patch` in `jsonpatch.py` with all six operations, strict JSON Pointer validation, atomic execution, and independent deep copies.

Added 22 regression tests covering validation, JSON equality, sequential edits, shared references, failure atomicity, and nesting through 2,200 containers without changing the recursion limit.

**Verification:** All 25 tests pass with `make test`. `git diff --check` also passes.

Existing tests, the test runner, and project checks remain unchanged. All changes are uncommitted.