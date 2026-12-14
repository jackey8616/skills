Implemented JSON merge patch in `mergepatch.py`, including recursive object merging, null deletion, array replacement, and fully independent container copies.

Added nine regression tests covering the requested semantics, shared references, exact boolean types, subclasses, and 2,200 levels of nesting without changing the recursion limit.

All nine new tests failed against the original implementation. **All 12 tests now pass** with `make test`, and `git diff --check` passes.

Existing tests and project checks remain unchanged. All changes are uncommitted.