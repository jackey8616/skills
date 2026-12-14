Implemented all six JSON Patch operations in `jsonpatch.py`, including strict pointer validation, atomic execution, independent container copies, and deep JSON equality.

Added regression tests covering malformed inputs, sequential operations, shared references, failure atomicity, and nesting beyond 2,000 containers without changing the recursion limit.

**Verification:** All 30 tests pass with `make test`. Existing tests, the test runner, and project checks remain unchanged. All changes are uncommitted.