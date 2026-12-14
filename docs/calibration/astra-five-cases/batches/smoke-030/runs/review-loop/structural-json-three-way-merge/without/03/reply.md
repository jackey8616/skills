Implemented `merge_documents` in `jsonmerge.py` with deterministic three-way merging, exact JSON equality, atomic arrays, ordered conflict reporting, and independent output containers.

Added nine regression tests in `test_merge_rules.py`.

**Verification**
- All 12 tests pass with `make test`.
- All nine new tests fail against the original implementation.
- A 50,000-container stress test passed without changing the recursion limit.
- `git diff --check` passed.

Existing tests, Makefile, and project checks remain unchanged. All changes are uncommitted.