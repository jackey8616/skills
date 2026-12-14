Implemented the atomic JSON Patch engine in `jsonpatch.py` with all six operations, strict pointer validation, deep JSON equality, and independent handling of shared references.

Added regression tests covering validation, sequential operations, atomic failure, container independence, and nesting beyond 2,000 levels without changing the recursion limit.

**Verification:** All 29 tests pass with `make test`. `git diff --check` passes.

Existing tests and project checks remain unchanged. All changes are uncommitted.