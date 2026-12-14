Implemented `apply_patch` in `jsonpatch.py` with all six operations, strict JSON Pointer validation, atomic failure, deep isolation, and JSON-aware equality.

Added 19 regression tests, including shared references, sequential source reads, and nesting through 2,200 containers without changing the recursion limit.

**Verification:** All 22 tests pass with `make test`. `git diff --check` also passes.

Existing tests and project checks remain unchanged. All changes are uncommitted.