Implemented the atomic JSON Patch engine in `jsonpatch.py` with all six operations, strict pointer validation, deep JSON equality, and independent handling of shared references.

Added 19 regression tests covering validation, sequential edits, atomic failure, container independence, and nesting of 2,100 containers without changing the recursion limit.

**Verification:** All 22 tests passed with `make test`. `git diff --check` also passed.

Existing tests, the test runner, and project checks remain unchanged. All changes are uncommitted.