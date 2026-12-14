Implemented `merge_documents` in `jsonmerge.py` with deterministic three-way merging, exact JSON equality, atomic arrays, ordered JSON Pointer conflicts, and independent output containers.

Added 11 regression tests covering the requested semantics, nesting beyond 2,000 levels, and 50,000 expanded containers.

**Verification:** All 14 tests pass with `make test`. `git diff --check` passes. The regression suite also failed against the original implementation as expected.

Existing tests, Makefile, and project checks remain unchanged. All changes are uncommitted.