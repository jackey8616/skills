Implemented the atomic JSON Patch engine in `jsonpatch.py` with all six operations, strict JSON Pointer validation, deep JSON equality, and independent handling of shared references.

Added 16 regression tests covering invalid inputs, atomicity, move and copy semantics, and nesting of 2,000 containers without changing the recursion limit.

**Verification:** All 19 tests pass with `make test`. `git diff --check` also passes.

Existing tests, the test runner, and project checks remain intact. Changes are uncommitted.