Implemented `apply_patch` in `jsonpatch.py` with all six operations, strict JSON Pointer validation, atomic execution, and independent deep copies.

Added 25 regression tests covering validation, JSON equality, sequential operations, shared references, atomic failures, and nesting beyond 2,000 containers without changing the recursion limit.

**Verification:** All 28 tests pass via `make test`. `git diff --check` also passes.

Existing tests and project checks remain intact. Changes are uncommitted.