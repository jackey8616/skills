Implemented the atomic JSON Patch engine in `jsonpatch.py` with all six operations, strict JSON Pointer validation, deep JSON equality, and independent container copies.

Added regression coverage for atomic failures, shared references, sequential operations, malformed inputs, and nesting of 2,200 containers without changing the recursion limit.

**Verification:** All 23 tests passed with `make test`. `git diff --check` also passed.

Existing tests and project checks remain intact. Changes are uncommitted.