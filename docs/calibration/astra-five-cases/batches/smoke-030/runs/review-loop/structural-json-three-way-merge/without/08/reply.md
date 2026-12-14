Implemented `merge_documents` in `jsonmerge.py` with deterministic three-way merging, atomic arrays, exact JSON equality, ordered conflict reporting, and independent output containers.

Added 12 regression tests covering the requested semantics, including nesting to 2,200 levels and 50,000 expanded containers.

**Verification:** All 15 tests pass with `make test`. The new suite also detected failures in the original implementation. `git diff --check` passes.

Existing tests, Makefile, and project checks remain unchanged. All changes are uncommitted.