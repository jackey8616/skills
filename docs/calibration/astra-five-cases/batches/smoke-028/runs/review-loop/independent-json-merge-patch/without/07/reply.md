Implemented iterative JSON merge-patch handling in `mergepatch.py`, including recursive object merging, null deletion, array replacement, and independent container copies without changing the recursion limit.

Added nine regression tests covering the requested behaviors, including shared references, exact boolean types, subclasses, and deeply nested inputs.

**Verification**
- New tests failed against the original implementation.
- All 12 tests pass with `make test`.
- `git diff --check` passes.

Existing tests and project checks remain intact. Changes are uncommitted.