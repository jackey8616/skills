Implemented `merge_documents` in `jsonmerge.py` with deterministic three-way merging, exact JSON equality, ordered conflict reporting, and independent output containers.

Added nine regression tests in `test_merge_documents.py`.

Verification:
- All 12 tests pass with `make test`.
- All nine new tests fail against the original implementation.
- Deep nesting and 50,000-container checks pass without changing the recursion limit.
- `git diff --check` passes.

Existing tests, Makefile, and project checks remain unchanged. All changes are uncommitted.