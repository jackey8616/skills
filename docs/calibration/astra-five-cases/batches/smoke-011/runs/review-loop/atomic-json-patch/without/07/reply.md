Implemented all six JSON Patch operations in `jsonpatch.py`, including atomic execution, strict pointer validation, independent deep copies, and iterative handling of deeply nested values.

Added 17 regression tests in `test_patch.py`, preserving existing coverage and project checks.

**Verification:** All 20 tests pass with `make test`, including nesting beyond 2,000 containers. `git diff --check` also passes.

Changes remain uncommitted in the working tree.