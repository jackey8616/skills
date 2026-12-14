Implemented all six JSON Patch operations in `jsonpatch.py`, with atomic application, strict pointer validation, exact JSON equality, and independent deep copies.

Added 23 regression tests covering validation, sequential edits, shared references, atomic failure, and nesting beyond 2,000 containers.

**Verification:** All 26 tests pass with `make test`. `git diff --check` also passes.

Existing tests and project checks remain unchanged. All changes are uncommitted.