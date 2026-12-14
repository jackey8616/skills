Implemented `merge_documents` in `jsonmerge.py` and added nine regression tests in `test_three_way.py`.

The implementation handles deterministic conflict ordering, JSON Pointer escaping, missing versus null, atomic arrays, exact JSON equality, and independent output containers without changing the recursion limit.

**Verification**
- All 12 tests pass with `make test`.
- Confirmed the regression suite fails against the original implementation.
- Additional checks passed at 16,666 levels of nesting and 50,000 expanded containers.
- `git diff --check` passed.

Existing tests, Makefile, and project checks remain unchanged. All changes are uncommitted.