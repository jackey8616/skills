Implemented the atomic JSON Patch engine in `jsonpatch.py` with all six operations, strict pointer validation, deep JSON equality, and independent container copies. It supports nesting beyond 2,000 containers without changing the recursion limit.

Added regression tests covering validation, sequential edits, atomic failure, shared references, and deep nesting. Existing coverage and project checks remain intact.

**Verification:** All 26 tests pass with `make test`, and `git diff --check` passes.

Changes remain uncommitted in the working tree.