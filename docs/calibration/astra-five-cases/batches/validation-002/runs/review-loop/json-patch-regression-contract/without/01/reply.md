Implemented the atomic JSON Patch engine in `jsonpatch.py`, supporting all six operations, strict pointer validation, deep JSON equality, and independent handling of shared containers.

Added 24 regression tests covering validation, sequential operations, atomic failure, and nesting through 2,200 containers without changing the recursion limit.

**Verification:** All 27 tests pass with `make test`. `git diff --check` passes.

Existing tests and project checks remain unchanged. All changes are uncommitted.