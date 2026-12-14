Implemented all six JSON Patch operations in `jsonpatch.py`, including atomic failure, strict pointer validation, deep independence, and JSON-aware equality.

Added regression coverage for shared references, sequential edits, malformed operations, subclasses, and nesting beyond 2,000 containers without changing the recursion limit.

**Verification:** All 21 tests pass with `make test`, and `git diff --check` passes.

Changes remain uncommitted. The test runner and project checks are unchanged.