Implemented all six JSON Patch operations in `jsonpatch.py`, including strict pointer validation, atomic updates, independent copies, and deep JSON equality.

Added 15 regression tests covering invalid operations, shared references, failure atomicity, and nesting through 2,200 containers.

**Verification:** All 18 tests pass with `make test`. Existing tests, the test runner, and project checks remain unchanged.

Changes are uncommitted in the working tree.