Implemented `merge_documents` in `jsonmerge.py` and added nine regression tests in `test_merge.py`.

The implementation handles deterministic three-way merging, atomic arrays, missing versus null, JSON equality, escaped conflict paths, and independent output containers without changing the recursion limit.

**Verification**
- All 12 tests pass with `make test`.
- The new regression suite fails against the original implementation.
- Verified 2,100 levels of nesting and 50,000 expanded containers.
- `git diff --check` passes.

Existing tests, Makefile, and project checks remain unchanged. All changes are uncommitted.