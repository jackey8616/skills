Implemented all six JSON Patch operations in `jsonpatch.py`, with atomic updates, strict pointer validation, independent copies, and deep JSON equality.

Added 16 regression tests covering the requested behaviors, including shared references and 2,200 levels of nesting without changing the recursion limit.

**Verification:** All 19 tests pass with `make test`. The original tests, test runner, and project checks remain unchanged. Changes are uncommitted.