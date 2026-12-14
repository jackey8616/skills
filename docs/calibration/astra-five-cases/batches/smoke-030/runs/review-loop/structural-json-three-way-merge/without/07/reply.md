Implemented `merge_documents` in `jsonmerge.py` and added 11 regression tests in `test_merge_rules.py`.

The implementation handles deterministic conflict ordering, missing versus null, atomic arrays, exact JSON equality, and independent output containers. It uses iterative traversal without changing the recursion limit.

**Verification**
- All 14 tests pass with `make test`.
- Confirmed the regression suite fails against the original implementation.
- A separate 50,000-level nesting check passed.
- `git diff --check` passed.

Existing tests, Makefile, and project checks remain unchanged. All changes are uncommitted.